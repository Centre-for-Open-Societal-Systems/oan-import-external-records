// One multibranch job, as oan-nidp-integration's and oan-land-api-integration's. Every branch and pull request is
// built and its modules installed into a throwaway database.
//   develop (not a pull request): publish the image to ECR and deploy it to dev, then publish the chart with that
//     image to oan-helm repository/develop/ (stage Chart, ci/package_chart.py).
//   staging (not a pull request; a merge from develop): no image is built for it; deploy to staging (QA) the image
//     develop published from the same source tree (ci/tree_image.py), so staging runs what dev ran, then promote
//     develop's chart of that tree to oan-helm repository/staging/ (Rancher oan-staging, from which UAT installs).
// Both deploy the oan-helm chart charts/oan-import-external-records as release oan-import-external-records in
// namespace farmer-services, with oan-helm's environments/<dev|staging>/values/oan-import-external-records.yaml read
// from OAN_HELM_REF (ci/deploy.sh). What has to exist first is in docs/CI_AND_DEPLOYMENT.md.

// The ECR registry of the account behind aws-ecr-creds (call inside withCredentials).
def ecrRegistry() {
    return sh(returnStdout: true, script: '''
      set +x
      account=$(aws sts get-caller-identity --query Account --output text)
      case "$account" in *[!0-9]*|'') exit 1 ;; esac
      test "${#account}" = 12
      printf '%s.dkr.ecr.%s.amazonaws.com' "$account" "$AWS_REGION"
    ''').trim()
}

pipeline {
    agent any
    options {
        disableConcurrentBuilds()
        timestamps()
        timeout(time: 40, unit: 'MINUTES')
    }
    environment {
        AWS_REGION = 'ap-south-1'
        ECR_REPOSITORY = 'eoan/import-external-records/odoo'
        HELM_RELEASE = 'oan-import-external-records'
        HELM_NAMESPACE = 'farmer-services'
        // The secret the chart reads its passwords from; CI creates it on the first deploy only.
        APP_SECRET = 'oan-import-external-records'
        // The chart and the environments' values live in oan-helm (public), not in this repository.
        OAN_HELM_REPO = 'https://github.com/Centre-for-Open-Societal-Systems/oan-helm.git'
        OAN_HELM_REF = 'main'
        HELM_CHART = 'charts/oan-import-external-records'
    }
    stages {
        stage('Build') {
            steps {
                checkout scm
                script {
                    // The release being worked towards, from init.yaml (as oan-helm's oan_version.py reads it), e.g.
                    // 0.1.0. A develop build is <version>-develop.<build>: the image tag and the version of the chart
                    // published with it (ci/package_chart.py). The modules keep their own versions.
                    def version = sh(returnStdout: true,
                        script: '''awk '/^version:/ { gsub(/["\\047]/, "", $2); print $2; exit }' init.yaml''').trim()
                    if (!(version ==~ /[0-9]+\.[0-9]+\.[0-9]+/)) {
                        error("Could not read version N.N.N from init.yaml: '${version}'")
                    }
                    def branch = (env.BRANCH_NAME ?: 'local').replaceAll('[^A-Za-z0-9.-]', '-').toLowerCase()
                    // Tags are immutable in ECR: the build number makes each one new.
                    env.IMAGE_TAG = "${version}-${branch}.${env.BUILD_NUMBER}"
                    env.SOURCE_COMMIT = sh(returnStdout: true, script: 'git rev-parse --verify HEAD').trim()
                }
                sh '''
                    set -eu
                    docker build --pull --label "org.opencontainers.image.revision=$SOURCE_COMMIT" \
                      -t "oan-ci/import-external-records:$IMAGE_TAG" .
                '''
            }
        }
        stage('Test') {
            steps {
                // The three modules install into a new database in the image just built.
                sh 'bash ci/install_check.sh "oan-ci/import-external-records:$IMAGE_TAG"'
            }
        }
        stage('Publish') {
            when { allOf { branch 'develop'; not { changeRequest() } } }
            steps {
                withCredentials([[$class: 'AmazonWebServicesCredentialsBinding', credentialsId: 'aws-ecr-creds']]) {
                    script { env.ECR_REGISTRY = ecrRegistry() }
                    sh '''
                        set -eu
                        set +x
                        export DOCKER_CONFIG
                        DOCKER_CONFIG=$(mktemp -d)
                        trap 'rm -rf "$DOCKER_CONFIG"' EXIT
                        aws ecr get-login-password --region "$AWS_REGION" |
                          docker login --username AWS --password-stdin "$ECR_REGISTRY"
                        python3 ci/ecr_repository.py ensure "$ECR_REPOSITORY"
                        image="$ECR_REGISTRY/$ECR_REPOSITORY:$IMAGE_TAG"
                        docker tag "oan-ci/import-external-records:$IMAGE_TAG" "$image"
                        docker push "$image"
                        digest=$(aws ecr describe-images --region "$AWS_REGION" --repository-name "$ECR_REPOSITORY" \
                          --image-ids "imageTag=$IMAGE_TAG" --query 'imageDetails[0].imageDigest' --output text)
                        echo "published $image ($digest)"
                        printf '%s' "$digest" > .image-digest
                        docker rmi "$image" >/dev/null || true
                        # The source tree's tag, by which a merge into staging finds this image.
                        python3 ci/tree_image.py tag "$IMAGE_TAG"
                    '''
                    script {
                        // The deploy (another agent) pins the image by this digest, as oan-helm does.
                        env.IMAGE_DIGEST = readFile('.image-digest').trim()
                        if (!(env.IMAGE_DIGEST ==~ /sha256:[0-9a-f]{64}/)) {
                            error("Could not read the published image's digest: '${env.IMAGE_DIGEST}'")
                        }
                    }
                }
            }
        }
        stage('Find the develop image') {
            when { allOf { branch 'staging'; not { changeRequest() } } }
            steps {
                withCredentials([[$class: 'AmazonWebServicesCredentialsBinding', credentialsId: 'aws-ecr-creds']]) {
                    script {
                        env.ECR_REGISTRY = ecrRegistry()
                        // Fails when develop never built this source tree.
                        def found = sh(returnStdout: true, script: 'python3 ci/tree_image.py find').trim().tokenize(' ')
                        if (found.size() != 2 || !(found[1] ==~ /sha256:[0-9a-f]{64}/)) {
                            error("Unexpected answer from ci/tree_image.py find: '${found.join(' ')}'")
                        }
                        // Kept apart from IMAGE_TAG, which names this build's local image (cleaned up in post).
                        env.STAGING_IMAGE_TAG = found[0]
                        env.STAGING_IMAGE_DIGEST = found[1]
                        echo "staging deploys ${env.ECR_REPOSITORY}:${found[0]} (${found[1]}), develop's build of this tree"
                    }
                }
            }
        }
        stage('Deploy (dev)') {
            when {
                beforeAgent true
                allOf { branch 'develop'; not { changeRequest() } }
            }
            agent { label 'oan-ci-deploy' }
            options { timeout(time: 20, unit: 'MINUTES') }
            steps {
                checkout scm
                withCredentials([file(credentialsId: 'farmer-dev-kubeconfig', variable: 'KUBECONFIG')]) {
                    sh 'bash ci/deploy.sh dev'
                }
            }
        }
        stage('Deploy (staging)') {
            when {
                beforeAgent true
                allOf { branch 'staging'; not { changeRequest() } }
            }
            agent { label 'oan-ci-deploy' }
            options { timeout(time: 20, unit: 'MINUTES') }
            steps {
                checkout scm
                withCredentials([file(credentialsId: 'staging-farmer-kubeconfig', variable: 'KUBECONFIG')]) {
                    withEnv(["IMAGE_TAG=${env.STAGING_IMAGE_TAG}", "IMAGE_DIGEST=${env.STAGING_IMAGE_DIGEST}"]) {
                        sh 'bash ci/deploy.sh staging'
                    }
                }
            }
        }
        // The chart in oan-helm's channels, as the other application repositories publish theirs (oan-helm
        // docs/chart-channels.md), after the deploy succeeded:
        //   develop: oan-helm's charts/oan-import-external-records with this build's image pinned by digest, version
        //            <init.yaml version>-develop.<build>, to repository/develop/.
        //   staging: the develop chart built from this source tree, its image also tagged
        //            <init.yaml version>-staging.<build> in ECR (same digest, nothing rebuilt), to repository/staging/:
        //            Rancher's oan-staging, from which UAT installs (oan-helm ati-release environments/ati/).
        // UNSTABLE (not failed) when it fails: the release already runs.
        stage('Chart') {
            when { allOf { anyOf { branch 'develop'; branch 'staging' }; not { changeRequest() } } }
            steps {
                catchError(buildResult: 'UNSTABLE', stageResult: 'UNSTABLE') {
                    withCredentials([[$class: 'AmazonWebServicesCredentialsBinding', credentialsId: 'aws-ecr-creds']]) {
                        script {
                            env.COMMIT_SUBJECT = sh(returnStdout: true, script: 'git log -1 --pretty=%s').trim()
                            if (env.BRANCH_NAME == 'develop') {
                                withEnv(["IMAGE_REPOSITORY=${env.ECR_REGISTRY}/${env.ECR_REPOSITORY}"]) {
                                    sh 'python3 ci/package_chart.py package'
                                }
                            } else {
                                // Tags the develop image for staging in ECR, so it needs aws-ecr-creds.
                                sh 'python3 ci/package_chart.py promote'
                            }
                        }
                    }
                    withCredentials([usernamePassword(credentialsId: 'oan-helm-fork-token',
                                                      usernameVariable: 'GH_USER', passwordVariable: 'GH_TOKEN')]) {
                        sh 'python3 ci/package_chart.py publish'
                    }
                }
            }
        }
    }
    post {
        always {
            sh '''
                docker rmi "oan-ci/import-external-records:$IMAGE_TAG" >/dev/null 2>&1 || true
            '''
        }
    }
}
