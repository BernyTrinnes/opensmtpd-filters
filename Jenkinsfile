#!/usr/bin/env groovy

@Library('microdots-shared-library') _

import org.jenkinsci.plugins.pipeline.modeldefinition.Utils

setBuildProperties()

try {
   timestamps {
      node {
         maskPasswords {
            try {
               // Checkout
               stage("GitHub Checkout") {
                  def scmVars = checkout scm
                  env.GIT_BRANCH = scmVars.GIT_BRANCH

                  // Change the version of the package, if needed
                  if (!(scmVars.GIT_BRANCH ==~ /main|master/)) {
                     def content = readFile 'src/opensmtpd_filters/__init__.py'
                     content = content.replaceAll(/"(.+)"/, "\"\$1+${env.BUILD_NUMBER}\"")
                     echo "Setting the version to '${content.split('"')[1]}'."
                     writeFile file: 'src/opensmtpd_filters/__init__.py', text: content
                  }
               }

               // Build
               stage("CI: Python Build - Tests") {
                  withPython(tool: 'Python-3.12', uv: true, uvVersion: 'latest', venv: '.venv', clear: true) {
                     sh 'uv pip install -r pyproject.toml --all-extras'
                     sh 'pytest --junit-xml=results/junit.xml --cov=src --cov-report=xml:results/coverage.xml tests/'
                  }
               }
               stage("CI: Python Build - Lint") {
                  withPython(tool: 'Python-3.12', uv: true, uvVersion: 'latest', venv: '.venv') {
                     sh 'uv pip install pylint'
                     sh 'pylint --verbose --jobs 0 --source-roots src --reports n --exit-zero . | tee results/pylint.log'
                  }
               }

               // Analysis
               stage("CI: SonarQube Analysis") {
                  withSonarQubeEnv("microdots SonarQube") {
                     env.SCANNER_HOME = tool 'SonarQube'
                     sh '''
                        $SCANNER_HOME/bin/sonar-scanner \
                            -Dsonar.projectKey=opensmtpd-filters \
                            -Dsonar.branch.name=$GIT_BRANCH \
                            -Dsonar.python.version=3.10 \
                            -Dsonar.sources=src \
                            -Dsonar.tests=tests \
                            -Dsonar.python.coverage.reportPaths=results/coverage.xml \
                            -Dsonar.python.xunit.reportPath=results/junit.xml \
                            -Dsonar.host.url=$SONAR_HOST_URL \
                            -Dsonar.token=$SONAR_AUTH_TOKEN
                     '''
                  }
               }
               stage("CI: SonarQube Quality Gate") {
                  timeout(time: 5, unit: 'MINUTES') {
                     waitForQualityGate abortPipeline: true
                  }
               }

               // Skip the creation and upload of the packages, if the build is triggered from a release branch
               def skipStage = env.GIT_BRANCH.startsWith('release/')
               // Create artefact and upload it to Nexus
               stage("CI: Python Build - Create Package") {
                  if (skipStage) {
                     echo "Skipping the stage - branch ${GIT_BRANCH}."
                     Utils.markStageSkippedForConditional(STAGE_NAME)
                     return
                  }

                  withPython(tool: 'Python-3.12', uv: true, uvVersion: 'latest', venv: '.venv') {
                     sh 'uv pip install build'
                     sh 'python -m build --outdir results --wheel .'
                  }
               }
               stage("CI: Python Build - Upload package") {
                  if (skipStage) {
                     echo "Skipping the stage - branch ${GIT_BRANCH}."
                     Utils.markStageSkippedForConditional(STAGE_NAME)
                     return
                  }

                  withPython(tool: 'Python-3.12', uv: true, uvVersion: 'latest', venv: '.venv') {
                     withCredentials([usernamePassword(credentialsId: 'e53babfa-9a58-409e-98fc-1f8304c41e8f', passwordVariable: 'NEXUS3_PASS', usernameVariable: 'NEXUS3_USER')]) {
                        sh 'uv pip install twine'
                        sh 'twine upload --repository-url $NEXUS3_PYPI_URL -u ${NEXUS3_USER} -p ${NEXUS3_PASS} results/*.whl'
                     }
                  }
               }

               currentBuild.result = 'SUCCESS'
            } catch (exception) {
               currentBuild.result = 'FAILURE'
               echo 'Exception occurred during the build.'
               throw exception
            } finally {
               if (env.isBuildAborted) {
                  currentBuild.result = 'ABORTED'
               }

               // Publish the test results
               junit allowEmptyResults: true, skipPublishingChecks: true, testResults: 'results/junit.xml'

               // Record the pylint results
               recordIssues(enabledForFailure: true, tool: pyLint(pattern: 'results/pylint.log'))
            }
         }
      }
   }
} finally {
   sendNotificationEmail()
}
