from k8s_troubleshooter.models.diagnosis import Diagnosis, Severity
from k8s_troubleshooter.reports.exporters import export_json, export_markdown


def test_report_exports(tmp_path) -> None:
    diagnosis = Diagnosis(
        incident_id="test-id",
        cluster_context="test-context",
        namespace="default",
        resource_name="demo",
        resource_type="Pod",
        category="Pod and container problems",
        severity=Severity.HIGH,
        observed_status="Running",
        summary="Test diagnosis",
    )
    json_path = export_json(diagnosis, tmp_path / "report.json")
    markdown_path = export_markdown(diagnosis, tmp_path / "report.md")
    assert json_path.exists()
    assert markdown_path.exists()
    assert "test-id" in markdown_path.read_text(encoding="utf-8")


def test_report_exports_redact_sensitive_values(tmp_path) -> None:
    diagnosis = Diagnosis(
        incident_id="test-id",
        cluster_context="test-context",
        namespace="default",
        resource_name="demo",
        resource_type="Pod",
        category="Pod and container problems",
        severity=Severity.HIGH,
        observed_status="Running",
        summary="token=never-print-this",
    )
    json_path = export_json(diagnosis, tmp_path / "report.json")
    markdown_path = export_markdown(diagnosis, tmp_path / "report.md")

    assert "never-print-this" not in json_path.read_text(encoding="utf-8")
    assert "never-print-this" not in markdown_path.read_text(encoding="utf-8")
