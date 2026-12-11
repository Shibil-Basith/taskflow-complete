pipeline {
    // Class lab: build on this Jenkins server itself. No separate agents.
    agent { label 'built-in' }
    options { timestamps(); disableConcurrentBuilds(); skipDefaultCheckout(true) }

    environment {
        // Students: change these values for your own two repositories and Docker Hub account.
        DOCKERHUB_USERNAME = "shibilbasith11"
        IMAGE_NAME = "taskflow"
        GITOPS_REPO_URL = "https://github.com/Shibil-Basith/student-app-gitops.git"
        GITOPS_BRANCH = "main"
        DOCKERHUB_CREDENTIALS_ID = "dockerhub-creds"
        GITOPS_CREDENTIALS_ID = "gitops-repo-creds"
        TRIVY_SEVERITY = "HIGH,CRITICAL"
    }

    stages {
        stage('Checkout Application') {
            steps {
                checkout scm
                script {
                    env.IMAGE_TAG = "v${env.BUILD_NUMBER}"
                    env.FULL_IMAGE = "${env.DOCKERHUB_USERNAME}/${env.IMAGE_NAME}:${env.IMAGE_TAG}"
                }
            }
        }
        stage('Test Application') {
            steps { sh 'docker build --pull --target test .' }
        }
        stage('Build Docker Image') {
            steps { sh 'docker build --pull -t "$FULL_IMAGE" .' }
        }
        stage('Trivy Image Scan') {
            steps {
                sh '''
                    trivy image --exit-code 1 --severity "$TRIVY_SEVERITY" \
                      --ignore-unfixed "$FULL_IMAGE"
                '''
            }
        }
        stage('Push Image to Docker Hub') {
            steps {
                withCredentials([usernamePassword(credentialsId: "${DOCKERHUB_CREDENTIALS_ID}",
                    usernameVariable: 'DOCKERHUB_USER', passwordVariable: 'DOCKERHUB_TOKEN')]) {
                    sh '''
                        set +x
                        set -eu
                        export DOCKER_CONFIG=$(mktemp -d)
                        trap 'rm -rf "$DOCKER_CONFIG"' EXIT
                        echo "$DOCKERHUB_TOKEN" | docker login --username "$DOCKERHUB_USER" --password-stdin
                        docker push "$FULL_IMAGE"
                        docker logout
                    '''
                }
            }
        }
        stage('Update GitOps Repository') {
            steps {
                withCredentials([usernamePassword(credentialsId: "${GITOPS_CREDENTIALS_ID}",
                    usernameVariable: 'GIT_USER', passwordVariable: 'GIT_TOKEN')]) {
                    sh '''
                        set -eu
                        rm -rf gitops-work
                        set +x
                        ASKPASS_FILE=$(mktemp)
                        trap 'rm -f "$ASKPASS_FILE"' EXIT
                        cat > "$ASKPASS_FILE" <<'ASKPASS'
#!/bin/sh
case "$1" in
  *Username*) printf '%s\n' "$GIT_USER" ;;
  *Password*) printf '%s\n' "$GIT_TOKEN" ;;
esac
ASKPASS
                        chmod 700 "$ASKPASS_FILE"
                        export GIT_ASKPASS="$ASKPASS_FILE" GIT_TERMINAL_PROMPT=0
                        git clone --branch "$GITOPS_BRANCH" "$GITOPS_REPO_URL" gitops-work
                        cd gitops-work
                        test "$(grep -Ec '^[[:space:]]*image:' deployment.yml)" -eq 2
                        sed -i -E "s#^([[:space:]]*image:)[[:space:]]*.*#\\1 ${FULL_IMAGE}#" deployment.yml
                        test "$(grep -Fc "image: ${FULL_IMAGE}" deployment.yml)" -eq 2
                        git config user.name "jenkins-bot"
                        git config user.email "jenkins-bot@example.invalid"
                        git add deployment.yml
                        if ! git diff --cached --quiet; then
                            git commit -m "Deploy taskflow ${IMAGE_TAG}"
                            git push origin "$GITOPS_BRANCH"
                        else
                            echo "No manifest change detected."
                        fi
                    '''
                }
            }
        }
    }
    post {
        always {
            sh 'docker image rm "$FULL_IMAGE" 2>/dev/null || true'
            deleteDir()
        }
    }
}
