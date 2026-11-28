$ErrorActionPreference = "Stop"
kubectl --context k3d-ai-k8s-troubleshooter delete namespace k8s-troubleshooter-lab --ignore-not-found=true
if ($LASTEXITCODE -ne 0) {
    throw "Lab namespace cleanup failed."
}
