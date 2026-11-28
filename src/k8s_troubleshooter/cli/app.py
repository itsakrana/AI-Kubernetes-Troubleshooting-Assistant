import json
import subprocess
from pathlib import Path

import typer

from k8s_troubleshooter.core.engine import DiagnosticEngine
from k8s_troubleshooter.reports.exporters import export_json, export_markdown
from k8s_troubleshooter.security.sanitize import sanitize_object

app = typer.Typer(help="Local-first Kubernetes troubleshooting assistant")
cluster_app = typer.Typer()
diagnose_app = typer.Typer()
scenarios_app = typer.Typer()
report_app = typer.Typer()
inspect_app = typer.Typer()
app.add_typer(cluster_app, name="cluster")
app.add_typer(diagnose_app, name="diagnose")
app.add_typer(scenarios_app, name="scenarios")
app.add_typer(report_app, name="report")
app.add_typer(inspect_app, name="inspect")

LAB_SCENARIOS = {
    "crashloop": ("Repeated application process exit", "crashloop/pod.yaml"),
    "image-pull": ("Invalid container image reference", "image-pull/pod.yaml"),
    "oom": ("Memory-capped container OOM", "oom/pod.yaml"),
    "scheduling": ("Impossible node selector", "scheduling/pod.yaml"),
    "probes": ("Readiness probe failure", "probes/pod.yaml"),
    "configuration": ("Missing ConfigMap reference", "configuration/pod.yaml"),
    "networking": ("Service selector with no matching Pods", "networking/service.yaml"),
    "storage": ("PVC requesting an unavailable StorageClass", "storage/pvc.yaml"),
    "jobs": ("Job that exits unsuccessfully", "jobs/job.yaml"),
}


@app.command()
def doctor() -> None:
    result = DiagnosticEngine().cluster_status()
    typer.echo(json.dumps(result, indent=2))


@app.command()
def namespaces() -> None:
    typer.echo("\n".join(DiagnosticEngine().list_namespaces()))


@app.command()
def pods(namespace: str = typer.Option("default", "--namespace", "-n")) -> None:
    typer.echo(json.dumps(sanitize_object(DiagnosticEngine().list_pods(namespace)), indent=2))


@cluster_app.command("status")
def cluster_status() -> None:
    typer.echo(json.dumps(sanitize_object(DiagnosticEngine().cluster_status()), indent=2))


@app.command()
def events(namespace: str = typer.Option("default", "--namespace", "-n")) -> None:
    engine = DiagnosticEngine()
    engine.collector.configure()
    typer.echo(json.dumps(sanitize_object(engine.collector.get_events(namespace)), indent=2))


@app.command("mcp")
def mcp_serve() -> None:
    from k8s_troubleshooter.mcp.server import serve

    serve()


@diagnose_app.command("pod")
def diagnose_pod(
    name: str,
    namespace: str = typer.Option("default", "--namespace", "-n"),
    export: str = typer.Option("json", "--export"),
) -> None:
    diagnosis = DiagnosticEngine().diagnose_pod(namespace, name)
    if export in {"json", "both"}:
        export_json(diagnosis, Path("artifacts") / f"{diagnosis.incident_id}.json")
    if export in {"markdown", "both"}:
        export_markdown(diagnosis, Path("artifacts") / f"{diagnosis.incident_id}.md")
    typer.echo(json.dumps(sanitize_object(diagnosis.model_dump(mode="json")), indent=2))


@diagnose_app.command("namespace")
def diagnose_namespace(namespace: str) -> None:
    engine = DiagnosticEngine()
    diagnoses = [engine.diagnose_pod(namespace, pod["name"]) for pod in engine.list_pods(namespace)]
    typer.echo(
        json.dumps(
            sanitize_object([item.model_dump(mode="json") for item in diagnoses]),
            indent=2,
        )
    )


@diagnose_app.command("job")
def diagnose_job(
    name: str,
    namespace: str = typer.Option("default", "--namespace", "-n"),
) -> None:
    diagnosis = DiagnosticEngine().diagnose_job(namespace, name)
    export_json(diagnosis, Path("artifacts") / f"{diagnosis.incident_id}.json")
    typer.echo(json.dumps(sanitize_object(diagnosis.model_dump(mode="json")), indent=2))


@inspect_app.command("service")
def inspect_service(
    name: str,
    namespace: str = typer.Option("default", "--namespace", "-n"),
) -> None:
    result = DiagnosticEngine().inspect_service(namespace, name)
    typer.echo(json.dumps(sanitize_object(result), indent=2))


@inspect_app.command("pvc")
def inspect_pvc(
    name: str,
    namespace: str = typer.Option("default", "--namespace", "-n"),
) -> None:
    result = DiagnosticEngine().inspect_pvc(namespace, name)
    typer.echo(json.dumps(sanitize_object(result), indent=2))


@scenarios_app.command("list")
def scenarios_list() -> None:
    for scenario_id, (description, _) in LAB_SCENARIOS.items():
        typer.echo(f"{scenario_id:16} {description}")


@scenarios_app.command("run")
def scenarios_run(scenario_id: str) -> None:
    if scenario_id not in LAB_SCENARIOS:
        raise typer.BadParameter(f"Unknown scenario. Choose one of: {', '.join(LAB_SCENARIOS)}")

    repository_root = Path(__file__).resolve().parents[3]
    namespace_manifest = repository_root / "k8s" / "lab" / "namespace.yaml"
    scenario_manifest = repository_root / "k8s" / "lab" / LAB_SCENARIOS[scenario_id][1]
    kubectl = [
        "kubectl",
        "--context",
        "k3d-ai-k8s-troubleshooter",
        "apply",
        "-f",
    ]
    try:
        namespace_result = subprocess.run(  # noqa: S603 - fixed kubectl command and repository-owned manifest
            [*kubectl, str(namespace_manifest)],
            check=True,
            capture_output=True,
            text=True,
            timeout=60,
        )
        scenario_result = subprocess.run(  # noqa: S603 - scenario path comes from fixed allowlist
            [*kubectl, str(scenario_manifest)],
            check=True,
            capture_output=True,
            text=True,
            timeout=60,
        )
    except FileNotFoundError as exc:
        typer.echo("kubectl was not found on PATH.", err=True)
        raise typer.Exit(code=1) from exc
    except subprocess.CalledProcessError as exc:
        message = exc.stderr or exc.stdout or "kubectl failed to apply the lab scenario."
        typer.echo(message, err=True)
        raise typer.Exit(code=1) from exc
    except subprocess.TimeoutExpired as exc:
        typer.echo("kubectl timed out while applying the lab scenario.", err=True)
        raise typer.Exit(code=1) from exc
    typer.echo(namespace_result.stdout, nl=False)
    typer.echo(scenario_result.stdout, nl=False)


@report_app.command("list")
def report_list() -> None:
    for item in sorted(Path("artifacts").glob("*"), reverse=True):
        if item.is_file():
            typer.echo(item)


@report_app.command("export")
def report_export(report_id: str) -> None:
    matches = list(Path("artifacts").glob(f"{report_id}*"))
    if not matches:
        raise typer.Exit(code=1)
    for item in matches:
        typer.echo(item)
