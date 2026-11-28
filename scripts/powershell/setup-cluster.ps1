$ErrorActionPreference = "Stop"
$k3dCommand = Get-Command k3d -ErrorAction SilentlyContinue
if ($k3dCommand) {
    $k3d = $k3dCommand.Source
} else {
    $wingetPackages = Join-Path $env:LOCALAPPDATA "Microsoft\WinGet\Packages"
    $k3dPackage = Get-ChildItem $wingetPackages -Directory -Filter "k3d.k3d*" -ErrorAction SilentlyContinue |
        Select-Object -First 1
    if ($k3dPackage) {
        $k3d = Join-Path $k3dPackage.FullName "k3d.exe"
    }
}
if (-not $k3d -or -not (Test-Path $k3d)) {
    throw "k3d is not installed. Install k3d and retry: https://k3d.io/"
}
if (-not (Get-Command kubectl -ErrorAction SilentlyContinue)) {
    throw "kubectl is not installed."
}
$clusters = & $k3d cluster list
if ($LASTEXITCODE -ne 0) {
    throw "Unable to list k3d clusters."
}
$clusterList = [string]::Join("`n", $clusters)
if ($clusterList -notmatch "(?m)^ai-k8s-troubleshooter\s") {
    & $k3d cluster create ai-k8s-troubleshooter --servers 1 --agents 0 --servers-memory 1g --no-lb
    if ($LASTEXITCODE -ne 0) {
        throw "k3d cluster creation failed with exit code $LASTEXITCODE."
    }
}
kubectl --context k3d-ai-k8s-troubleshooter wait --for=condition=Ready --all nodes --timeout=180s
if ($LASTEXITCODE -ne 0) {
    throw "The k3d server node did not become Ready."
}
kubectl --context k3d-ai-k8s-troubleshooter get nodes
if ($LASTEXITCODE -ne 0) {
    throw "Unable to query nodes in the new k3d cluster."
}
