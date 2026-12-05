
pipeline {
    agent {
        label 'ubuntu-agent'
    }

    options {
        timestamps()
    }

    parameters {
        booleanParam(
            name: 'RUN_QUALITY_CHECKS',
            defaultValue: true,
            description: 'Run Ruff code quality checks?'
        )
    }

    stages {

        stage('Checkout') {
            steps {
                checkout scm

                sh '''
                    echo "Project files:"
                    ls -la
                '''
            }
        }

        stage('Check Environment') {
            steps {
                sh '''
                    echo "Python:"
                    python3 --version

                    echo "Git:"
                    git --version
                '''
            }
        }

        stage('Create Virtual Environment') {
            steps {
                sh '''
                    python3 -m venv .venv
                    .venv/bin/python -m pip install --upgrade pip
                '''
            }
        }

        stage('Install Code Quality Tool') {
            steps {
                sh '''
                    .venv/bin/pip install -r requirements-dev.txt
                '''
            }
        }

        stage('Code Quality Check') {
            when {
                expression {
                    params.RUN_QUALITY_CHECKS
                }
            }

            steps {
                sh '''
                    .venv/bin/ruff check .
                '''
            }
        }
        stage('Manual Approval') {
            steps {
        input message: 'Do you approve continuing the RAG pipeline?',
              ok: 'Yes, continue'
            }
        }
        stage('Shell Practice') {
            steps {
                sh '''
                    echo "Starting Jenkins Shell Practice"

                    echo "Hostname:"
                    hostname

                    echo "Current User:"
                    whoami

                    echo "Python Version:"
                    python3 --version

                    echo "Git Version:"
                    git --version

                    echo "Practice Completed"
                '''
            }
        }
    }

    post {
        success {
            echo 'RAG CI Pipeline completed successfully!'
        }

        failure {
            echo 'RAG CI Pipeline failed!'
        }

        always {
            echo 'Pipeline finished.'
        }
    }
}
