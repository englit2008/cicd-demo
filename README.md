# cicd-demo — Secure Container Pipeline

[![CI](https://github.com/englit2008/cicd-demo/actions/workflows/ci.yml/badge.svg)](https://github.com/englit2008/cicd-demo/actions/workflows/ci.yml)
![Python 3.13](https://img.shields.io/badge/python-3.13-blue)
![Signed with cosign](https://img.shields.io/badge/signed-cosign-green)
![SBOM SPDX](https://img.shields.io/badge/SBOM-SPDX-orange)

A production-style CI/CD pipeline for a containerized Python API. In this pipeline, **code reaches the registry only after it is tested, scanned for vulnerabilities and signed**. Every published image ships with a Software Bill of Materials and can be verified with a single command.

> **The problem it solves:** teams often push Docker images straight from a laptop or an unchecked pipeline. Nobody knows what is inside them, whether they contain known CVEs, or whether the image in production is the one CI built. This repository shows how to close all three gaps with free, open-source tooling.

---

## What this demonstrates

| Capability | How |
|---|---|
| Automated testing and linting | `pytest` and `ruff` on every push and pull request |
| Vulnerability gate | **Trivy** blocks the pipeline on fixable HIGH/CRITICAL CVEs, *before* anything is published |
| Security dashboard | Scan results are uploaded as SARIF to GitHub's **Security** tab |
| Multi-architecture images | One image for `linux/amd64` and `linux/arm64` (Docker Buildx + QEMU) |
| Keyless image signing | **cosign** + GitHub OIDC, so there are no private keys to store or leak |
| SBOM | **Syft** generates an SPDX SBOM, attached to the image as a signed attestation |
| Build provenance | BuildKit provenance attestation (`mode=max`) |
| Supply-chain hygiene | All actions pinned to commit SHAs and kept current by Dependabot |
| Hardened container | Multi-stage build, non-root user, healthcheck, minimal context |

## Pipeline

```mermaid
flowchart LR
    A[Push / PR] --> B[Lint & test<br/>ruff, pytest]
    B --> C[Build image<br/>local only]
    C --> D{Trivy:<br/>fixable HIGH/CRITICAL?}
    D -- yes --> X[Pipeline fails<br/>nothing published]
    D -- no --> E{main branch?}
    E -- no --> F[PR checks pass]
    E -- yes --> G[Build & push<br/>amd64 + arm64 to GHCR]
    G --> H[cosign sign<br/>keyless, by digest]
    H --> I[Syft SBOM<br/>signed attestation]
```

| Job | Runs on | Permissions |
|---|---|---|
| **Lint & test** | every push and PR | `contents: read` |
| **Build & scan image** | every push and PR | `contents: read`, `security-events: write` |
| **Publish & sign** | `main` only | `contents: read`, `packages: write`, `id-token: write` |

Each job asks only for the permissions it needs, and the default for the whole workflow is read-only.

## The application

A small FastAPI service backed by Redis. It is intentionally simple, so the focus stays on delivery.

| Endpoint | Purpose |
|---|---|
| `GET /` | Increments a visit counter in Redis and returns the build version |
| `GET /health/live` | Liveness: the process is up (no dependency checks) |
| `GET /health/ready` | Readiness: returns `503` if Redis is unreachable |

Liveness and readiness are separate on purpose. They map directly to Kubernetes `livenessProbe` and `readinessProbe`. The `version` field is the git commit SHA, injected at build time, so you can always tell which build is running.

## Quick start

**Run locally with Docker Compose:**

```bash
git clone https://github.com/englit2008/cicd-demo.git && cd cicd-demo
make up
curl localhost:8000/
curl localhost:8000/health/ready
```

**Run the published image:**

```bash
docker run --rm -p 8000:8000 ghcr.io/englit2008/cicd-demo:latest
```

**Run tests:**

```bash
python3 -m venv .venv && source .venv/bin/activate
make install && make lint && make test
```

## Verify the image yourself

Anyone can confirm that an image was built by this repository's CI workflow on `main` and has not been tampered with:

```bash
cosign verify ghcr.io/englit2008/cicd-demo:latest \
  --certificate-identity "https://github.com/englit2008/cicd-demo/.github/workflows/ci.yml@refs/heads/main" \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com
```

Inspect the attached SBOM:

```bash
cosign verify-attestation ghcr.io/englit2008/cicd-demo:latest --type spdxjson \
  --certificate-identity "https://github.com/englit2008/cicd-demo/.github/workflows/ci.yml@refs/heads/main" \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com \
  | jq -r '.payload' | base64 -d | jq '.predicate.packages | length'
```

Each run also publishes the SBOM as a downloadable artifact and writes the exact digest-pinned verify command to the run's **Summary** page.

## The security gate in action

A pull request that adds an outdated dependency (`requests==2.19.0`, which has known HIGH-severity CVEs) is blocked before anything is published:

| Pull request blocked | Trivy findings | Green pipeline on `main` |
|---|---|---|
| ![PR blocked](docs/screenshots/pr-blocked.png) | ![Trivy table](docs/screenshots/trivy-table.png) | ![Pipeline green](docs/screenshots/pipeline-green.png) |

## Design decisions

- **Scan before publish.** The image is built and scanned locally in the runner first. Only a clean build moves on to the multi-arch push, which reuses the same cached layers.
- **`ignore-unfixed: true`.** The gate fails only on vulnerabilities that already have a fix. Failing on CVEs nobody can patch yet blocks delivery and makes nothing safer. Unfixed findings stay visible in the Security tab.
- **Sign the digest, not the tag.** Tags are mutable. Signatures and the SBOM are bound to the immutable `sha256` digest.
- **Keyless over key-based signing.** The signing identity is the workflow itself (`repo + workflow + branch`), recorded in the public Rekor transparency log. There are no long-lived secrets.
- **Actions pinned to commit SHAs.** Version tags can be force-moved to malicious commits. The March 2026 `trivy-action` compromise did exactly that. Dependabot proposes SHA updates weekly, and CI has to pass before they are merged.
- **Workflow security linting.** The workflow is checked with [zizmor](https://github.com/zizmorcore/zizmor) and has no findings.

## Project structure

```
cicd-demo/
├── app/main.py                # FastAPI service
├── tests/test_main.py         # API and health-check tests (fakeredis)
├── Dockerfile                 # multi-stage, non-root, HEALTHCHECK
├── docker-compose.yml         # app + Redis with healthcheck and volume
├── Makefile                   # install / lint / test / up / down / logs
├── .github/
│   ├── workflows/ci.yml       # the pipeline
│   └── dependabot.yml         # weekly updates: actions, pip, docker
└── docs/screenshots/          # images used in this README
```

## Tech stack

Python 3.13 · FastAPI · Redis · Docker · Docker Compose · GitHub Actions · GHCR · Trivy · Syft · cosign / Sigstore · Dependabot · ruff · pytest

## Possible next steps

- Deploy the signed image to Kubernetes with a policy engine (Kyverno) that **rejects unsigned images**
- Add OpenTelemetry tracing and a Grafana dashboard
- Switch the base image to distroless to shrink the attack surface further
