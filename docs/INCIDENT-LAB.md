# Incident Lab

All resources use the dedicated `k8s-troubleshooter-lab` namespace. Individual scenarios are in `k8s/lab`.

## Setup

```powershell
.\scripts\powershell\setup-cluster.ps1
kubectl apply -f k8s/lab/namespace.yaml
.\scripts\powershell\run-scenario.ps1 -Scenario crashloop
kubectl get pods -n k8s-troubleshooter-lab
kubectl get events -n k8s-troubleshooter-lab --sort-by=.lastTimestamp
```

Available scenario names: `crashloop`, `image-pull`, `oom`, `scheduling`, `probes`, `configuration`, `networking`, `storage`, and `jobs`.

## Cleanup

```powershell
.\scripts\powershell\cleanup-lab.ps1
```

Cluster deletion requires explicit confirmation:

```powershell
.\scripts\powershell\cleanup-cluster.ps1
```
