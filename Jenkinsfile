// =============================================================================
// DevOpsPilot — Declarative Jenkins CI/CD Pipeline (Capstone Deliverable)
// Flow: GitHub -> Test -> Docker Build -> Docker Hub (arvl7) -> App EC2 -> Health Check
//
// Required Jenkins Credentials (configure in Manage Jenkins -> Credentials):
//   1. dockerhub-creds  (Username with password: Docker Hub user + access token)
//   2. ec2-ssh-key      (SSH Username with private key: App EC2 ubuntu key)
//
// Optional Jenkins Parameters / Global Environment Defaults:
//   - APP_EC2_HOST (or global env DEFAULT_APP_EC2_HOST for webhook auto-deploys)
//   - APP_EC2_USER (or global env DEFAULT_APP_EC2_USER, default: ubuntu)
//   - DEPLOY_DIR   (or global env DEFAULT_DEPLOY_DIR, default: /opt/devopspilot)
// =============================================================================

pipeline {
    agent any

    triggers {
        githubPush()
    }

    options {
        timestamps()
        disableConcurrentBuilds()
        timeout(time: 30, unit: 'MINUTES')
        buildDiscarder(logRotator(numToKeepStr: '15'))
    }

    parameters {
        string(name: 'APP_EC2_HOST', defaultValue: '', description: 'Target App EC2 IP/DNS (leave empty to use Jenkins global env DEFAULT_APP_EC2_HOST)')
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
                    env.TARGET_HOST = (params.APP_EC2_HOST?.trim()) ?: (env.DEFAULT_APP_EC2_HOST?.trim()) ?: ''
                    env.TARGET_USER = (params.APP_EC2_USER?.trim()) ?: (env.DEFAULT_APP_EC2_USER?.trim()) ?: 'ubuntu'
                    env.TARGET_DIR  = (params.DEPLOY_DIR?.trim())   ?: (env.DEFAULT_DEPLOY_DIR?.trim())   ?: '/opt/devopspilot'
                    echo "Building commit ${env.GIT_SHORT_SHA} (image tag: ${env.IMAGE_TAG})"
                    if (params.SKIP_DEPLOY) {
                        echo "Deploy target: SKIPPED (SKIP_DEPLOY=true)"
                    } else if (env.TARGET_HOST) {
                        echo "Deploy target: ${env.TARGET_USER}@${env.TARGET_HOST}:${env.TARGET_DIR}"
                    } else {
                        echo "Deploy target: NOT SET (pass APP_EC2_HOST or set Jenkins global env var DEFAULT_APP_EC2_HOST for webhook auto-deploy)"
                    }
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
                    return !params.SKIP_DEPLOY && env.TARGET_HOST?.trim()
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
                        REMOTE_USER="${TARGET_USER:-$SSH_CRED_USER}"
                        TMP_KEY="$(mktemp)"
                        trap 'rm -f "$TMP_KEY"' EXIT
                        cp "$SSH_KEY_FILE" "$TMP_KEY"
                        chmod 600 "$TMP_KEY"

                        echo "Deploying image tag ${IMAGE_TAG} to ${REMOTE_USER}@${TARGET_HOST}:${TARGET_DIR}..."

                        ssh -i "$TMP_KEY" -o StrictHostKeyChecking=accept-new "${REMOTE_USER}@${TARGET_HOST}" \
                            "mkdir -p ${TARGET_DIR}/deployment/docker"

                        scp -i "$TMP_KEY" -o StrictHostKeyChecking=accept-new \
                            deployment/docker/docker-compose.prod.yml \
                            deployment/docker/nginx.conf \
                            "${REMOTE_USER}@${TARGET_HOST}:${TARGET_DIR}/deployment/docker/"

                        ssh -i "$TMP_KEY" -o StrictHostKeyChecking=accept-new "${REMOTE_USER}@${TARGET_HOST}" "
                            set -e
                            cd ${TARGET_DIR}/deployment/docker
                            export IMAGE_TAG=${IMAGE_TAG}
                            docker compose -f docker-compose.prod.yml pull
                            docker compose -f docker-compose.prod.yml up -d
                            docker compose -f docker-compose.prod.yml restart nginx
                            sleep 8
                            docker compose -f docker-compose.prod.yml exec -T backend alembic upgrade head
                            docker compose -f docker-compose.prod.yml ps
                        "
                    '''
                }
            }
        }

        stage('Health Check') {
            when {
                expression {
                    return !params.SKIP_DEPLOY && env.TARGET_HOST?.trim()
                }
            }
            steps {
                sh '''
                    set -e
                    echo "Verifying deployed backend health endpoint at http://${TARGET_HOST}/api/v1/health..."
                    for i in $(seq 1 12); do
                        CODE=$(curl -s -o /tmp/health_body.txt -w "%{http_code}" "http://${TARGET_HOST}/api/v1/health" || echo "000")
                        if [ "$CODE" -ge 200 ] && [ "$CODE" -lt 300 ]; then
                            cat /tmp/health_body.txt
                            echo ""
                            echo "Health check PASSED on attempt ${i} (HTTP ${CODE})."
                            rm -f /tmp/health_body.txt
                            exit 0
                        fi
                        echo "Attempt ${i}/12 returned HTTP ${CODE}; retrying in 5s..."
                        sleep 5
                    done
                    echo "ERROR: Health check failed after 12 attempts. Last response:"
                    cat /tmp/health_body.txt || true
                    rm -f /tmp/health_body.txt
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
