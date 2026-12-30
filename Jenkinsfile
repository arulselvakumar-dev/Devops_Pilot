// =============================================================================
// DevOpsPilot — Declarative Jenkins CI/CD Pipeline (Capstone Deliverable)
// Flow: GitHub -> Test -> Docker Build -> Docker Hub (arvl7) -> App EC2 -> Health Check
//
// Required Jenkins Credentials (configure in Manage Jenkins -> Credentials):
//   1. dockerhub-creds  (Username with password: Docker Hub user + access token)
//   2. ec2-ssh-key      (SSH Username with private key: App EC2 ubuntu key)
//
// Optional Jenkins Parameters / Environment Overrides:
//   - APP_EC2_HOST      (Public/Private IP or DNS of target App EC2 server)
//   - APP_EC2_USER      (SSH user on App EC2, default: ubuntu)
//   - DEPLOY_DIR        (Directory on App EC2 holding compose & .env files)
// =============================================================================

pipeline {
    agent any

    options {
        timestamps()
        disableConcurrentBuilds()
        timeout(time: 30, unit: 'MINUTES')
        buildDiscarder(logRotator(numToKeepStr: '15'))
    }

    parameters {
        string(name: 'APP_EC2_HOST', defaultValue: '', description: 'Target App EC2 IP/DNS (leave empty to skip SSH deploy stage)')
        string(name: 'APP_EC2_USER', defaultValue: 'ubuntu', description: 'SSH username for App EC2')
        string(name: 'DEPLOY_DIR', defaultValue: '/opt/devopspilot', description: 'Remote deployment directory on App EC2')
        booleanParam(name: 'SKIP_DEPLOY', defaultValue: false, description: 'Build and push images only without SSH deployment')
    }

    environment {
        DOCKERHUB_USER = 'arvl7'
        BACKEND_IMAGE  = "${DOCKERHUB_USER}/devopspilot-backend"
        FRONTEND_IMAGE = "${DOCKERHUB_USER}/devopspilot-frontend"
        IMAGE_TAG      = "${BUILD_NUMBER}"
    }

    stages {
        stage('Checkout') {
            steps {
                checkout scm
                script {
                    env.GIT_SHORT_SHA = sh(script: 'git rev-parse --short HEAD', returnStdout: true).trim()
                    echo "Building commit ${env.GIT_SHORT_SHA} (image tag: ${env.IMAGE_TAG})"
                }
            }
        }

        stage('Backend Tests') {
            steps {
                dir('backend') {
                    sh '''
                        python3 -m venv .venv
                        . .venv/bin/activate
                        pip install --upgrade pip
                        pip install -r requirements.txt
                        pytest
                    '''
                }
            }
        }

        stage('Frontend Tests & Build') {
            steps {
                dir('frontend') {
                    sh '''
                        npm ci
                        npm test
                        npm run build
                    '''
                }
            }
        }

        stage('Build Docker Images') {
            steps {
                sh '''
                    docker build -t "${BACKEND_IMAGE}:${IMAGE_TAG}" -t "${BACKEND_IMAGE}:latest" ./backend
                    docker build \
                        --build-arg VITE_API_BASE_URL=/api/v1 \
                        --build-arg VITE_APP_NAME=DevOpsPilot \
                        --build-arg VITE_AUTH_REQUIRED=true \
                        -t "${FRONTEND_IMAGE}:${IMAGE_TAG}" \
                        -t "${FRONTEND_IMAGE}:latest" \
                        ./frontend
                    docker images "${BACKEND_IMAGE}"
                    docker images "${FRONTEND_IMAGE}"
                '''
            }
        }

        stage('Push to Docker Hub') {
            steps {
                withCredentials([usernamePassword(
                    credentialsId: 'devops',
                    usernameVariable: 'DH_USER',
                    passwordVariable: 'DH_PASS'
                )]) {
                    sh '''
                        echo "$DH_PASS" | docker login -u "$DH_USER" --password-stdin
                        docker push "${BACKEND_IMAGE}:${IMAGE_TAG}"
                        docker push "${BACKEND_IMAGE}:latest"
                        docker push "${FRONTEND_IMAGE}:${IMAGE_TAG}"
                        docker push "${FRONTEND_IMAGE}:latest"
                        docker logout
                    '''
                }
            }
        }

        stage('Deploy to App EC2') {
            when {
                expression {
                    return !params.SKIP_DEPLOY && params.APP_EC2_HOST?.trim()
                }
            }
            steps {
                withCredentials([sshUserPrivateKey(
                    credentialsId: 'ec2-ssh-key',
                    keyFileVariable: 'SSH_KEY_FILE',
                    usernameVariable: 'SSH_CRED_USER'
                )]) {
                    sh '''
                        set -e
                        REMOTE_USER="${APP_EC2_USER:-$SSH_CRED_USER}"
                        TMP_KEY="$(mktemp)"
                        trap 'rm -f "$TMP_KEY"' EXIT
                        cp "$SSH_KEY_FILE" "$TMP_KEY"
                        chmod 600 "$TMP_KEY"

                        ssh -i "$TMP_KEY" -o StrictHostKeyChecking=accept-new "${REMOTE_USER}@${APP_EC2_HOST}" \
                            "mkdir -p ${DEPLOY_DIR}/deployment/docker"

                        scp -i "$TMP_KEY" -o StrictHostKeyChecking=accept-new \
                            deployment/docker/docker-compose.prod.yml \
                            deployment/docker/nginx.conf \
                            "${REMOTE_USER}@${APP_EC2_HOST}:${DEPLOY_DIR}/deployment/docker/"

                        ssh -i "$TMP_KEY" -o StrictHostKeyChecking=accept-new "${REMOTE_USER}@${APP_EC2_HOST}" "
                            set -e
                            cd ${DEPLOY_DIR}/deployment/docker
                            export IMAGE_TAG=${IMAGE_TAG}
                            docker compose -f docker-compose.prod.yml pull
                            docker compose -f docker-compose.prod.yml up -d
                            sleep 5
                            docker compose -f docker-compose.prod.yml exec -T backend alembic upgrade head
                        "
                    '''
                }
            }
        }

        stage('Health Check') {
            when {
                expression {
                    return !params.SKIP_DEPLOY && params.APP_EC2_HOST?.trim()
                }
            }
            steps {
                sh '''
                    set -e
                    echo "Verifying deployed backend health endpoint..."
                    for i in 1 2 3 4 5 6; do
                        if curl -fsS "http://${APP_EC2_HOST}/api/v1/health"; then
                            echo ""
                            echo "Health check PASSED on attempt ${i}."
                            exit 0
                        fi
                        echo "Attempt ${i} not ready yet; retrying in 5s..."
                        sleep 5
                    done
                    echo "ERROR: Health check failed after 6 attempts."
                    exit 1
                '''
            }
        }
    }

    post {
        always {
            sh 'docker image prune -f || true'
        }
        success {
            echo "DevOpsPilot pipeline SUCCEEDED — images pushed: ${BACKEND_IMAGE}:${IMAGE_TAG}, ${FRONTEND_IMAGE}:${IMAGE_TAG}"
        }
        failure {
            echo "DevOpsPilot pipeline FAILED — inspect console output and stage logs above."
        }
    }
}
