"""Package the oan-import-external-records chart with this build's image, promote it to staging and publish it to oan-helm.

Run by the Jenkins stage "Chart" of every develop and staging build. The steps are oan-helm's scripts/ci/app_chart.py,
as in the other application repositories; this file only holds the constants of this repository and loads that file at
OAN_HELM_SCRIPTS_REF:

    package_chart.py version   the chart version, also the image tag: <init.yaml version>-develop.<BUILD_NUMBER> on
                               develop, <init.yaml version>-staging.<BUILD_NUMBER> on staging
    package_chart.py package   develop: writes built-chart/oan-import-external-records-<version>.tgz with the image
                               pinned by digest
    package_chart.py promote   staging: the develop chart of this source tree, its image also tagged for staging
    package_chart.py publish   adds built-chart/ to repository/<branch>/ of oan-helm (Rancher oan-develop, oan-staging)

Unlike those repositories, the chart is not in this repository: it is oan-helm's charts/oan-import-external-records,
the one ci/deploy.sh installs. package copies it from OAN_HELM_REPO at OAN_HELM_REF (the Jenkinsfile's, default main)
to helm/ first, so the published chart is the one dev runs.

See the docstring of app_chart.py for the environment each action needs.
"""

import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OAN_HELM = "https://github.com/Centre-for-Open-Societal-Systems/oan-helm.git"
# The publishing scripts (scripts/ci) of oan-helm: pinned, moved on purpose.
OAN_HELM_SCRIPTS_REF = "9e8968bbf34a8efe41a45d98b91f92d9e69f403e"
CHART = "oan-import-external-records"
CHART_SOURCE = "charts/" + CHART

CONFIG = {
    "chart": CHART,
    "source_repository": "Centre-for-Open-Societal-Systems/oan-import-external-records",
    "release_name": "oan-import-external-records",
    "release_namespace": "farmer-services",
    # Paths in oan-helm, where the environments' values are.
    "values_overlay": "environments/dev/values/oan-import-external-records.yaml",
    "image_path": "image",
    "version": {"file": "init.yaml", "pattern": r"(?m)^version:\s*[\"']?(\d+\.\d+\.\d+)[\"']?\s*(?:#.*)?$"},
    "promote": {
        "release_name": "oan-import-external-records",
        "release_namespace": "farmer-services",
        "values_overlay": "environments/staging/values/oan-import-external-records.yaml",
    },
}


def git(*args, cwd):
    subprocess.run(["git"] + list(args), cwd=str(cwd), check=True)


def sparse_clone(work, name, ref, paths, repository=OAN_HELM):
    """`paths` of `repository` at `ref` (branch or commit), without the rest of the repository."""
    target = work / name
    git("clone", "--quiet", "--filter=blob:none", "--sparse", "--no-checkout", repository, str(target), cwd=ROOT)
    git("sparse-checkout", "set", *paths, cwd=target)
    git("checkout", "--quiet", ref, cwd=target)
    return target


def load_app_chart(work):
    """scripts/ci of oan-helm at OAN_HELM_SCRIPTS_REF."""
    target = sparse_clone(work, "oan-helm-scripts", OAN_HELM_SCRIPTS_REF, ["scripts/ci"])
    spec = importlib.util.spec_from_file_location("oan_app_chart", str(target / "scripts/ci/app_chart.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def fetch_chart(work):
    """oan-helm's chart, at the ref ci/deploy.sh installs, to helm/<chart> where app_chart.py packages it from."""
    ref = os.environ.get("OAN_HELM_REF") or "main"
    source = sparse_clone(work, "oan-helm-chart", ref, [CHART_SOURCE], os.environ.get("OAN_HELM_REPO") or OAN_HELM)
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=str(source), check=True, stdout=subprocess.PIPE,
                            universal_newlines=True).stdout.strip()
    target = ROOT / "helm" / CHART
    shutil.rmtree(str(target), ignore_errors=True)
    target.parent.mkdir(exist_ok=True)
    shutil.copytree(str(source / CHART_SOURCE), str(target))
    print("chart %s from oan-helm %s (%s)" % (CHART, ref, commit[:12]))


if __name__ == "__main__":
    work = Path(tempfile.mkdtemp(prefix="oan-helm-"))
    try:
        if sys.argv[1:] == ["package"]:
            fetch_chart(work)
        sys.exit(load_app_chart(work).main(CONFIG, ROOT))
    finally:
        shutil.rmtree(str(work), ignore_errors=True)
