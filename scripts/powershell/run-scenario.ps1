param(
    [Parameter(Mandatory=$true)]
    [ValidateSet("crashloop","image-pull","oom","scheduling","probes","configuration","networking","storage","jobs")]
    [string]$Scenario
)
$ErrorActionPreference = "Stop"
$context = "k3d-ai-k8s-troubleshooter"
$contexts = kubectl config get-contexts -o name
if ($LASTEXITCODE -ne 0 -or $contexts -notcontains $context) {
    throw "Kubernetes context '$context' is unavailable. Run setup-cluster.ps1 first."
}
kubectl --context $context apply -f "$PSScriptRoot\..\..\k8s\lab\namespace.yaml"
if ($LASTEXITCODE -ne 0) {
    throw "Unable to create the dedicated lab namespace in context '$context'."
}
$manifest = switch ($Scenario) {
    "crashloop" { "crashloop/pod.yaml" }
    "image-pull" { "image-pull/pod.yaml" }
    "oom" { "oom/pod.yaml" }
    "scheduling" { "scheduling/pod.yaml" }
    "probes" { "probes/pod.yaml" }
    "configuration" { "configuration/pod.yaml" }
    "networking" { "networking/service.yaml" }
    "storage" { "storage/pvc.yaml" }
    "jobs" { "jobs/job.yaml" }
}
kubectl --context $context apply -f "$PSScriptRoot\..\..\k8s\lab\$manifest"
if ($LASTEXITCODE -ne 0) {
    throw "Scenario '$Scenario' could not be applied."
}
