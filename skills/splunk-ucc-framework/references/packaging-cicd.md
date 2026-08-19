# Packaging & CI/CD — UCC Framework

## VS Code + Splunk Extension

The VS Code extension (ID: `Splunk.splunk`) integrates UCC natively.

### Available commands:
- `Splunk: Build Add-on` → `ucc-gen build`
- `Splunk: Package Add-on` → `ucc-gen package`
- `Splunk: Debug Add-on` → attaches the Python debugger to Splunk

### Recommended settings.json:
```json
{
  "splunk.pythonInterpreterPath": "${workspaceFolder}/.venv/bin/python",
  "splunk.uccFramework.sourcePath": "${workspaceFolder}/package",
  "splunk.uccFramework.outputPath": "${workspaceFolder}/output"
}
```

---

## ucc-gen build — full options

```bash
ucc-gen build \
  --source package/ \              # source folder (default: package/)
  --ta-version 1.2.3 \             # version (otherwise: Git tag)
  --output output/ \               # output folder (default: output/)
  --python-binary-name python3 \   # Python used to install the libs
  --verbose                        # detailed logs
```

### Automatic versioning from Git tags:
```bash
git tag -a v1.2.3 -m "Release 1.2.3"
ucc-gen build --source package/   # automatically uses "1.2.3"
```

---

## additional_packaging.py

Script run after the build for additional transformations.

```python
# additional_packaging.py (at the project root)
import os
import shutil

def additional_packaging(output_path: str) -> None:
    """
    output_path: path to the output/ta_my_addon/ folder
    """
    # Example: copy a custom file
    shutil.copy(
        "custom_lookups/my_lookup.csv",
        os.path.join(output_path, "lookups", "my_lookup.csv")
    )
    
    # Example: remove a generated file
    unwanted = os.path.join(output_path, "default", "unwanted.conf")
    if os.path.exists(unwanted):
        os.remove(unwanted)
```

Then in `globalConfig.json`:
```json
{
  "meta": {
    "name": "ta_my_addon",
    ...
  },
  "additionalPackaging": "additional_packaging.py"
}
```

---

## requirements.txt — Python dependencies

Place `requirements.txt` at the project root (or inside `package/`).
UCC installs the dependencies into `output/lib/` via pip during the build.

```text
requests>=2.28.0
solnlib>=5.2.0
splunktaucclib>=6.0.0
# Avoid packages with compiled .so files for cross-OS portability
# ❌ google-cloud-bigquery  (ships .so files)
# ✅ requests, httpx, pydantic...
```

> ⚠️ Packages containing `.so` files (C extensions) are not portable across OSes.
> Splunk Cloud enforces an allowlist of pre-installed packages.

---

## GitHub Actions — workflow CI/CD

```yaml
# .github/workflows/build.yml
name: Build and Test TA

on:
  push:
    branches: [main, develop]
  pull_request:

jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0   # required for git tags (UCC versioning)

      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: "3.11"

      - name: Install UCC
        run: |
          python -m venv .venv
          source .venv/bin/activate
          pip install splunk-add-on-ucc-framework

      - name: Build TA
        run: |
          source .venv/bin/activate
          ucc-gen build --source package/ --ta-version ${{ github.ref_name }}

      - name: Package TA
        run: |
          source .venv/bin/activate
          ucc-gen package --path output/

      - name: Upload artifact
        uses: actions/upload-artifact@v4
        with:
          name: ta-package
          path: "*.tar.gz"

  test:
    runs-on: ubuntu-latest
    needs: build
    steps:
      - uses: actions/checkout@v4
      - name: Run unit tests
        run: |
          python -m pytest tests/ -v
```

---

## GitLab CI/CD — workflow complet

```yaml
# .gitlab-ci.yml
stages:
  - test
  - build
  - package
  - release

variables:
  PIP_CACHE_DIR: "$CI_PROJECT_DIR/.cache/pip"
  PYTHON_VERSION: "3.11"

# Cache pip entre les jobs
cache:
  paths:
    - .cache/pip
    - .venv/

# ── Job : tests unitaires ─────────────────────────────────────────────────────
unit-tests:
  stage: test
  image: python:${PYTHON_VERSION}-slim
  script:
    - python -m venv .venv
    - source .venv/bin/activate
    - pip install pytest pytest-cov splunk-add-on-ucc-framework
    - pip install -r requirements.txt
    - pytest tests/ -v --cov=package/bin --cov-report=xml
  coverage: '/TOTAL.*\s+(\d+%)$/'
  artifacts:
    reports:
      coverage_report:
        coverage_format: cobertura
        path: coverage.xml
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH == "main"'
    - if: '$CI_COMMIT_BRANCH == "develop"'

# ── Job : build ───────────────────────────────────────────────────────────────
build-ta:
  stage: build
  image: python:${PYTHON_VERSION}-slim
  before_script:
    - apt-get update -qq && apt-get install -y git   # git requis pour le versioning
    - python -m venv .venv
    - source .venv/bin/activate
    - pip install splunk-add-on-ucc-framework
  script:
    - source .venv/bin/activate
    # Use the Git tag if available, otherwise the short SHA
    - |
      if [ -n "$CI_COMMIT_TAG" ]; then
        TA_VERSION="${CI_COMMIT_TAG#v}"   # strips the leading "v" if present
      else
        TA_VERSION="0.0.0-${CI_COMMIT_SHORT_SHA}"
      fi
    - echo "Building version $TA_VERSION"
    - ucc-gen build --source package/ --ta-version "$TA_VERSION"
  artifacts:
    paths:
      - output/
    expire_in: 1 hour
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
    - if: '$CI_COMMIT_BRANCH == "main"'
    - if: '$CI_COMMIT_TAG'

# ── Job : package ─────────────────────────────────────────────────────────────
package-ta:
  stage: package
  image: python:${PYTHON_VERSION}-slim
  needs: [build-ta]
  before_script:
    - python -m venv .venv
    - source .venv/bin/activate
    - pip install splunk-add-on-ucc-framework
  script:
    - source .venv/bin/activate
    - ucc-gen package --path output/
    - ls -lh *.tar.gz
  artifacts:
    name: "ta_my_addon-${CI_COMMIT_TAG:-$CI_COMMIT_SHORT_SHA}"
    paths:
      - "*.tar.gz"
    expire_in: 7 days
  rules:
    - if: '$CI_COMMIT_BRANCH == "main"'
    - if: '$CI_COMMIT_TAG'

# ── Job : AppInspect ──────────────────────────────────────────────────────────
appinspect:
  stage: package
  image: python:${PYTHON_VERSION}-slim
  needs: [build-ta]
  before_script:
    - pip install splunk-appinspect
  script:
    - splunk-appinspect inspect output/ta_my_addon/ --mode precert --included-tags cloud
  allow_failure: false
  rules:
    - if: '$CI_COMMIT_TAG'

# ── Job : GitLab Release (sur tag uniquement) ─────────────────────────────────
release:
  stage: release
  image: registry.gitlab.com/gitlab-org/release-cli:latest
  needs: [package-ta, appinspect]
  script:
    - echo "Creating release for $CI_COMMIT_TAG"
  release:
    tag_name: "$CI_COMMIT_TAG"
    name: "Release $CI_COMMIT_TAG"
    description: "Splunk TA build — version ${CI_COMMIT_TAG#v}"
    assets:
      links:
        - name: "ta_my_addon-${CI_COMMIT_TAG#v}.tar.gz"
          url: "${CI_PROJECT_URL}/-/jobs/artifacts/${CI_COMMIT_TAG}/raw/ta_my_addon-${CI_COMMIT_TAG#v}.tar.gz?job=package-ta"
  rules:
    - if: '$CI_COMMIT_TAG'
```

### Key differences: GitLab vs GitHub Actions

| | GitHub Actions | GitLab CI |
|---|---|---|
| Tag trigger | `on: push: tags` | `if: '$CI_COMMIT_TAG'` |
| Version from tag | `${{ github.ref_name }}` | `$CI_COMMIT_TAG` (strip the `v` with `${CI_COMMIT_TAG#v}`) |
| Artifacts | `upload-artifact` | `artifacts: paths:` |
| pip cache | `actions/cache` | native `cache: paths:` |
| `fetch-depth: 0` | checkout option | `git fetch --unshallow` if needed |

### Useful GitLab CI variables for UCC

```yaml
variables:
  # Optional: pass the version manually from the GitLab UI
  TA_VERSION:
    value: ""
    description: "Force a specific version (e.g. 1.2.3). Empty = from Git tag."
```

Then in the script:
```bash
VERSION="${TA_VERSION:-${CI_COMMIT_TAG#v}}"
VERSION="${VERSION:-0.0.0-${CI_COMMIT_SHORT_SHA}}"
ucc-gen build --source package/ --ta-version "$VERSION"
```

### GitLab Container Registry (custom image with UCC preinstalled)

To speed up pipelines, build a dedicated Docker image:

```dockerfile
# Dockerfile.ucc-builder
FROM python:3.11-slim
RUN apt-get update && apt-get install -y git && rm -rf /var/lib/apt/lists/*
RUN pip install splunk-add-on-ucc-framework splunk-appinspect pytest
```

```bash
docker build -f Dockerfile.ucc-builder -t registry.gitlab.com/myorg/ucc-builder:latest .
docker push registry.gitlab.com/myorg/ucc-builder:latest
```

Then in `.gitlab-ci.yml`:
```yaml
build-ta:
  image: registry.gitlab.com/myorg/ucc-builder:latest
  # the install before_script is no longer needed
```

---

## Jenkins — declarative Jenkinsfile

```groovy
// Jenkinsfile (at the project root)
pipeline {
    agent {
        docker {
            image 'python:3.11-slim'
            args '-u root'   // required for apt-get
        }
    }

    environment {
        PIP_CACHE_DIR = "${WORKSPACE}/.cache/pip"
    }

    options {
        buildDiscarder(logRotator(numToKeepStr: '10'))
        timeout(time: 30, unit: 'MINUTES')
        timestamps()
    }

    stages {

        // ── Preparation ────────────────────────────────────────────────────────
        stage('Setup') {
            steps {
                sh '''
                    apt-get update -qq && apt-get install -y git
                    python -m venv .venv
                    . .venv/bin/activate
                    pip install --upgrade pip
                    pip install splunk-add-on-ucc-framework splunk-appinspect pytest pytest-cov
                    pip install -r requirements.txt
                '''
            }
        }

        // ── Tests unitaires ────────────────────────────────────────────────────
        stage('Unit Tests') {
            steps {
                sh '''
                    . .venv/bin/activate
                    pytest tests/ -v \
                        --cov=package/bin \
                        --cov-report=xml:coverage.xml \
                        --junitxml=test-results.xml
                '''
            }
            post {
                always {
                    junit 'test-results.xml'
                    recordCoverage(tools: [[parser: 'COBERTURA', pattern: 'coverage.xml']])
                }
            }
        }

        // ── Build ──────────────────────────────────────────────────────────────
        stage('Build') {
            steps {
                script {
                    // Determine the version: manual parameter > Git tag > short SHA
                    def taVersion = params.TA_VERSION?.trim()
                    if (!taVersion) {
                        // Get the exact tag on the current commit (strips the leading "v")
                        // IMPORTANT: use single quotes inside sh() so Groovy does not
                        // interpolate ${...} — let the shell handle the expansion
                        def gitTag = sh(
                            script: 'git describe --tags --exact-match 2>/dev/null | sed \'s/^v//\' || true',
                            returnStdout: true
                        ).trim()

                        if (gitTag) {
                            taVersion = gitTag
                        } else {
                            // No tag: dev version based on the short SHA
                            // GIT_COMMIT is a Jenkins variable (string), not Groovy — take the first 7 chars
                            def shortSha = env.GIT_COMMIT ? env.GIT_COMMIT.take(7) : 'unknown'
                            taVersion = "0.0.0-${shortSha}"
                        }
                    }
                    env.TA_VERSION = taVersion
                    echo "Building TA version: ${taVersion}"
                }
                sh '''
                    . .venv/bin/activate
                    ucc-gen build --source package/ --ta-version "${TA_VERSION}"
                '''
            }
        }

        // ── Package ────────────────────────────────────────────────────────────
        stage('Package') {
            steps {
                sh '''
                    . .venv/bin/activate
                    ucc-gen package --path output/
                    ls -lh *.tar.gz
                '''
            }
            post {
                success {
                    archiveArtifacts artifacts: '*.tar.gz', fingerprint: true
                }
            }
        }

        // ── AppInspect ─────────────────────────────────────────────────────────
        stage('AppInspect') {
            when {
                anyOf {
                    branch 'main'
                    tag pattern: 'v\\d+\\.\\d+\\.\\d+', comparator: 'REGEXP'
                }
            }
            steps {
                sh '''
                    . .venv/bin/activate
                    splunk-appinspect inspect output/ta_my_addon/ \
                        --mode precert \
                        --included-tags cloud \
                        --output-file appinspect-report.json
                '''
            }
            post {
                always {
                    archiveArtifacts artifacts: 'appinspect-report.json', allowEmptyArchive: true
                }
            }
        }
    }

    post {
        always {
            cleanWs()   // cleans the workspace after every build
        }
        failure {
            mail(
                to: 'team@example.com',
                subject: "❌ TA Build Failed: ${currentBuild.fullDisplayName}",
                body: "Build failed: ${env.BUILD_URL}"
            )
        }
        success {
            echo "✅ TA ${env.TA_VERSION} built and packaged successfully."
        }
    }
}
```

### Manual version parameter

Add at the top of the pipeline to allow forcing a version from the Jenkins UI:

```groovy
pipeline {
    parameters {
        string(
            name: 'TA_VERSION',
            defaultValue: '',
            description: 'Force a specific version (e.g. 1.2.3). Empty = from Git tag.'
        )
    }
    ...
}
```

### Dedicated Docker agent (prebuilt image)

Rather than installing UCC on every build, use a custom image:

```groovy
agent {
    docker {
        image 'myregistry.example.com/ucc-builder:latest'
        registryUrl 'https://myregistry.example.com'
        registryCredentialsId 'docker-registry-creds'
    }
}
```

```dockerfile
# Dockerfile.ucc-builder
FROM python:3.11-slim
RUN apt-get update && apt-get install -y git && rm -rf /var/lib/apt/lists/*
RUN pip install splunk-add-on-ucc-framework splunk-appinspect pytest pytest-cov
```

### Key differences: Jenkins vs GitLab/GitHub

| | GitHub Actions | GitLab CI | Jenkins |
|---|---|---|---|
| Config file | `.github/workflows/*.yml` | `.gitlab-ci.yml` | `Jenkinsfile` |
| Version from tag | `${{ github.ref_name }}` | `${CI_COMMIT_TAG#v}` | `git describe --tags` |
| Artifacts | `upload-artifact` | `artifacts: paths:` | `archiveArtifacts` |
| Test reports | Actions tab | JUnit reports | `junit` step |
| Coverage | Codecov / Actions | native `coverage:` | `recordCoverage` |
| Cleanup | automatic | `expire_in:` | `cleanWs()` |
| Docker agent | `runs-on` + `container` | `image:` | `agent { docker {} }` |

### Recommended Jenkins plugins

- **Pipeline** — declarative Jenkinsfile support
- **Docker Pipeline** — `agent { docker {} }`
- **JUnit** — test result publishing
- **Coverage** (or Cobertura) — coverage reports
- **Git** — Git integration (usually bundled already)
- **Blue Ocean** (optional) — modern pipeline UI

---

## Checklist before Splunkbase packaging

- [ ] `app.manifest` filled in (compatible scmVersion, splunkVersion)
- [ ] `README/inputs.conf.spec` and `README/ta_my_addon_settings.conf.spec` up to date
- [ ] `default/app.conf` — `[launcher]` author + description complete
- [ ] No credentials or tokens in the source code
- [ ] `lib/` contains no packages with non-portable `.so` files
- [ ] Tested on Splunk Enterprise + Splunk Cloud (Python compatibility)
- [ ] AppInspect passing: `splunk-appinspect inspect output/ta_my_addon/ --mode precert`

---

## Splunk AppInspect (pre-publication validation)

```bash
pip install splunk-appinspect

# Standard validation
splunk-appinspect inspect output/ta_my_addon/

# Splunk Cloud mode validation
splunk-appinspect inspect output/ta_my_addon/ --mode precert --included-tags cloud
```
