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
    throw "k3d is not installed."
}
$confirmation = Read-Host "Delete cluster ai-k8s-troubleshooter? Type DELETE to confirm"
if ($confirmation -ne "DELETE") {
    Write-Host "Cancelled."
    exit 0
}
& $k3d cluster delete ai-k8s-troubleshooter
if ($LASTEXITCODE -ne 0) {
    throw "k3d cluster deletion failed with exit code $LASTEXITCODE."
}
