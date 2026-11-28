from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles

from k8s_troubleshooter.ai.gemini import GeminiAnalyzer
from k8s_troubleshooter.config import get_settings
from k8s_troubleshooter.core.engine import DiagnosticEngine
from k8s_troubleshooter.security.sanitize import sanitize_object

app = FastAPI(
    title="AI Kubernetes Troubleshooting Assistant",
    version="0.1.0",
)
engine = DiagnosticEngine()
settings = get_settings()
gemini = GeminiAnalyzer(
    api_key=settings.gemini_api_key,
    model=settings.gemini_model,
    enabled=settings.ai_enabled,
)

web_dir = Path(__file__).resolve().parent.parent / "web" / "static"
web_dir.mkdir(parents=True, exist_ok=True)
app.mount("/static", StaticFiles(directory=web_dir), name="static")


@app.get("/", response_class=HTMLResponse)
def dashboard() -> HTMLResponse:
    index = web_dir / "index.html"
    if index.exists():
        return HTMLResponse(index.read_text(encoding="utf-8"))
    return HTMLResponse("<h1>Dashboard initialization in progress</h1>")


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok", "mode": "local-only" if not gemini.enabled else "ai-enabled"}


@app.get("/api/status")
def status() -> dict:
    return sanitize_object(engine.cluster_status())


@app.get("/api/namespaces")
def namespaces() -> dict:
    try:
        return {"namespaces": engine.list_namespaces()}
    except Exception as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.get("/api/pods")
def pods(namespace: str = Query(default="default")) -> dict:
    try:
        return sanitize_object({"namespace": namespace, "pods": engine.list_pods(namespace)})
    except Exception as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.get("/api/diagnose/pod/{name}")
def diagnose_pod(name: str, namespace: str = Query(default="default")) -> dict:
    try:
        diagnosis = engine.diagnose_pod(namespace, name)
        context = sanitize_object(diagnosis.model_dump(mode="json"))
        ai, ai_status = gemini.analyze(context)
        if ai:
            diagnosis.ai_model = settings.gemini_model
            diagnosis.ai_status = "gemini"
            diagnosis.summary = ai.summary
            diagnosis.recommended_commands.extend(ai.investigation_commands)
            diagnosis.potential_remediation.extend(ai.potential_fixes)
            diagnosis.verification_steps.extend(ai.verification_steps)
            diagnosis.missing_evidence.extend(ai.missing_evidence)
        else:
            diagnosis.ai_status = ai_status
        return sanitize_object(diagnosis.model_dump(mode="json"))
    except Exception as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.get("/api/diagnose/job/{name}")
def diagnose_job(name: str, namespace: str = Query(default="default")) -> dict:
    try:
        return sanitize_object(engine.diagnose_job(namespace, name).model_dump(mode="json"))
    except Exception as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.get("/api/inspect/service/{name}")
def inspect_service(name: str, namespace: str = Query(default="default")) -> dict:
    try:
        return sanitize_object(engine.inspect_service(namespace, name))
    except Exception as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.get("/api/inspect/pvc/{name}")
def inspect_pvc(name: str, namespace: str = Query(default="default")) -> dict:
    try:
        return sanitize_object(engine.inspect_pvc(namespace, name))
    except Exception as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.get("/api/reports")
def reports() -> dict:
    artifacts = Path("artifacts")
    return {
        "reports": [
            {"name": item.name, "path": str(item)}
            for item in sorted(artifacts.glob("*"), reverse=True)
            if item.is_file()
        ]
    }


@app.get("/api/reports/download")
def download_report(path: str) -> FileResponse:
    candidate = (Path("artifacts") / Path(path).name).resolve()
    if not candidate.is_file():
        raise HTTPException(status_code=404, detail="Report not found")
    return FileResponse(candidate)
