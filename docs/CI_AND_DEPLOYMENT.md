# CI and deployment

One multibranch Jenkins job reads the [`Jenkinsfile`](../Jenkinsfile), as oan-nidp-integration's and
oan-land-api-integration's do. The Helm chart and the environments' values are in
[oan-helm](https://github.com/Centre-for-Open-Societal-Systems/oan-helm): `charts/oan-import-external-records` and
`environments/<dev|staging>/values/oan-import-external-records.yaml`.

| Branch | Build | Test | Publish to ECR | Deploy |
|---|---|---|---|---|
| `develop` (a push or a merge) | yes | yes | yes | dev |
| `staging` (a merge of `develop`) | yes | yes | no: the image `develop` built from the same tree | staging (QA) |
| Pull requests and other branches | yes | yes | no | no |

* **Build**: the [`Dockerfile`](../Dockerfile) image (Odoo 17 with the three modules), with `--pull`.
* **Test**: [`ci/install_check.sh`](../ci/install_check.sh) starts a throwaway PostgreSQL 16 on a private Docker
  network, installs `g2p_ati_gen2_publish` (and with it the other two modules) into a new database in the image just
  built, and checks that all three are `installed`. Everything it starts is removed afterwards.
* **Publish** (`develop`): `aws-ecr-creds`, `ap-south-1`, repository `eoan/import-external-records/odoo`, tag
  `<version>-develop.<build>` (version from [`init.yaml`](../init.yaml), e.g. `0.1.0`; the modules keep their own
  versions), plus the tag
  `tree-<git tree hash>` on the same image. [`ci/ecr_repository.py`](../ci/ecr_repository.py) creates the repository
  the first time, with immutable tags and scan on push.
* **Find the develop image** (`staging`): [`ci/tree_image.py`](../ci/tree_image.py) finds the image tagged with the
  merged tree, so staging runs exactly the build dev ran. The build fails if `develop` never built that tree: merge
  into `staging` only after `develop`'s build has finished.
* **Deploy**: on the `oan-ci-deploy` agent, [`ci/deploy.sh`](../ci/deploy.sh) `dev|staging` clones oan-helm `main`
  and runs `helm upgrade --install oan-import-external-records` in namespace `farmer-services`, pinned to the image
  digest. Staging adds `--reset-values --atomic`.
* **Chart** (after the deploy; UNSTABLE, not failed, when it fails): [`ci/package_chart.py`](../ci/package_chart.py),
  the steps of oan-helm's `scripts/ci/app_chart.py` as in the other application repositories
  (oan-helm `docs/chart-channels.md`). `develop` packages oan-helm's `charts/oan-import-external-records` (at
  `OAN_HELM_REF`, as deployed) with the image pinned by digest, version `<init.yaml version>-develop.<build>`, and
  publishes it to oan-helm `repository/develop/`. `staging` promotes the develop chart of the same source tree:
  its image also gets the tag `<init.yaml version>-staging.<build>` in ECR (same digest, nothing rebuilt), and
  the chart is published to `repository/staging/`, Rancher's `oan-staging`, from which UAT installs. Needs the
  Jenkins credential `oan-helm-fork-token` and `helm` on the build agent.

| | dev | staging (QA) |
|---|---|---|
| Jenkins credential (ServiceAccount farmer/farmer-ci) | `farmer-dev-kubeconfig` | `staging-farmer-kubeconfig` |
| Namespace and deployer rights | oan-pula-integration `ci/k8s/farmer-services-deploy-rbac.yaml` | oan-helm `environments/staging/rbac/farmer-services-deployer-rbac.yaml` |

## What gets installed in `farmer-services`

| Pod | Kind | What it does |
|---|---|---|
| `oan-import-external-records-odoo` | Deployment + Service (8069), 5 Gi filestore volume | Odoo; its init containers install or upgrade the modules first |
| `oan-import-external-records-postgres-0` | StatefulSet + 10 Gi volume | Odoo's own database `oan` |
| `oan-import-external-records-ecr-refresh` | CronJob, every 6 hours | Keeps the ECR pull secret `oan-import-external-records-ecr` fresh |

On every start of the pod (so on every deploy of a new image) the `modules` init container upgrades the three
modules before Odoo serves; on the first start it installs them into a new database `oan`.

Only `farmer-services` is read or changed. Sending to the registry is off at install
(`g2p_ati_gen2_publish.enabled` = `False`), so a deploy sends nothing to the Farmer Registry. oan-helm's values fill
in the Partner API URL (`http://farmer-registry-partner-api.farmer.svc.cluster.local`) only while the parameter is
empty, so a value changed in Settings is kept.

## Before the first deploy

Done once, by an administrator.

1. **Jenkins**: a multibranch job for this repository, like oan-nidp-integration's. It uses the existing credentials
   `aws-ecr-creds`, `farmer-dev-kubeconfig` and `staging-farmer-kubeconfig`, and the `oan-ci-deploy` agent. The
   build agent needs Docker and access to Docker Hub (`odoo:17.0`, `postgres:16`).
2. **ECR**: `aws-ecr-creds` may create and push to `eoan/import-external-records/*`; the nodes' IAM role may pull
   it.
3. **oan-helm**: the chart change is merged into `main` (the deploy stops with a clear message until then).
4. **Namespace and access**: `farmer-services` already exists on dev and staging with `farmer-ci`'s rights (made for
   oan-pula-integration, oan-land-api-integration and oan-nidp-integration). Nothing more is needed.

The first deploy creates the Secret `oan-import-external-records` with three random passwords:
`POSTGRES_PASSWORD`, `ODOO_MASTER_PASSWORD` (Odoo's master password) and `ODOO_ADMIN_PASSWORD` (the user `admin`'s
first password). Keep the Secret: the database volume was created with its `POSTGRES_PASSWORD`.

## Logging in

There is no public route yet (oan-helm `virtualService`, off until a host is agreed):

```bash
kubectl -n farmer-services get secret oan-import-external-records -o jsonpath='{.data.ODOO_ADMIN_PASSWORD}' | base64 -d; echo
kubectl -n farmer-services port-forward svc/oan-import-external-records-odoo 8069:8069
```

Open http://localhost:8069 and log in as `admin`. Then set up users, roles and master data as in the
[README](../README.md#configure).

## Turning on sending to the registry

Only once it is agreed, in Imported Records → Configurations → Settings: check the Partner API URL and turn on
**Send farmers to the Registry**. Deliveries are listed under Configurations → Registry Deliveries.

## Checking a deploy

```bash
kubectl get pods -n farmer-services -l app.kubernetes.io/instance=oan-import-external-records -o wide
kubectl logs -n farmer-services deploy/oan-import-external-records-odoo -c modules     # install or upgrade
kubectl logs -n farmer-services deploy/oan-import-external-records-odoo --tail=50
kubectl port-forward -n farmer-services svc/oan-import-external-records-odoo 8069:8069
curl http://localhost:8069/web/health        # {"status": "pass"}
```
