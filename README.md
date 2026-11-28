# AI Kubernetes Troubleshooting Assistant

Local-first, production-inspired Kubernetes incident diagnosis for engineers.

> Docker is optional for local development. Run the application directly in its Python virtual environment with the command below.

## Overview

This project combines read-only Kubernetes evidence collection, deterministic incident rules, optional Gemini diagnosis, a FastAPI dashboard, a Typer CLI, and a local MCP server. It is designed for a lightweight Windows laptop lab and does not require cloud infrastructure.

## Initial setup

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
troubleshooter --help
```

## Security baseline

- The application defaults to local-only diagnostics.
- Gemini is disabled unless `GEMINI_API_KEY` and `AI_ENABLED=true` are configured.
- Kubernetes access is read-only.
- API keys and Kubernetes secret values are never logged or sent to Gemini.
- The web server binds to `127.0.0.1` by default.

## Gemini configuration

Copy `.env.example` to `.env`, set `GEMINI_API_KEY`, and optionally set `GEMINI_MODEL`. Never commit `.env`.

## Project status

Current verified state and remaining environment prerequisites are maintained in `IMPLEMENTATION_PLAN.md`.

## Key features

- Bounded, read-only Kubernetes collection and relationship-aware Pod diagnosis
- Deterministic rules for container termination, pending Pods, scheduling evidence, and probe failures
- Optional Gemini structured analysis with local-only fallback
- FastAPI dashboard, Typer CLI, JSON/Markdown reports, and local STDIO MCP tools
- Resource-constrained k3d incident lab manifests and synthetic demo support
- Non-root Docker image, least-privilege RBAC, and GitHub Actions CI

## Architecture

See `docs/ARCHITECTURE.md`. The API, CLI, and MCP server share the diagnostic engine. Gemini is optional and receives sanitized evidence only.

## Application startup

```powershell
.\.venv\Scripts\Activate.ps1
python -m k8s_troubleshooter.main
```

Open `http://127.0.0.1:8000`.

The backend and dashboard run locally without Docker. Kubernetes data and diagnosis require a reachable kubeconfig context; without one, the dashboard still loads and reports the cluster as unavailable.

## CLI

```powershell
troubleshooter --help
troubleshooter doctor
troubleshooter cluster status
troubleshooter namespaces
troubleshooter pods --namespace default
troubleshooter diagnose pod POD_NAME --namespace default --export both
troubleshooter events --namespace default
troubleshooter mcp
```

## Gemini

Copy `.env.example` to `.env`, set `GEMINI_API_KEY`, and set `AI_ENABLED=true`. Keep the key local and never commit `.env`. The default remains local-only.

## Testing

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\ruff.exe format --check src tests
.\.venv\Scripts\ruff.exe check src tests
```

## Docker

```powershell
docker build -t k8s-troubleshooter:test .
docker run --rm -p 127.0.0.1:8000:8000 k8s-troubleshooter:test
```

Docker commands require Docker Desktop's Linux engine to be running.

## Lightweight k3d cluster and incident lab

The PowerShell setup script creates one K3s server node (1 GiB memory limit), no agents, and no load balancer. Cluster creation is explicit; it is never performed automatically by the application.

```powershell
.\scripts\powershell\setup-cluster.ps1
.\scripts\powershell\run-scenario.ps1 -Scenario crashloop
kubectl get pods -n k8s-troubleshooter-lab
.\.venv\Scripts\troubleshooter.exe diagnose pod POD_NAME --namespace k8s-troubleshooter-lab
.\scripts\powershell\cleanup-lab.ps1
```

Inspect `docs/INCIDENT-LAB.md` for the scenario list and cleanup details. The cluster setup script requires Docker Desktop's Linux engine and installed `k3d`/`kubectl`.

## Known limitations

- Live Kubernetes and Gemini behavior are environment-dependent and marked as UNVERIFIED until tested.
- k3d is not required for the offline unit/demo workflows but is required for live incident lab validation.
- HPA, metrics, ingress, and cluster-component checks depend on optional components and may report evidence unavailable.
