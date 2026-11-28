import json
from pathlib import Path

from k8s_troubleshooter.models.diagnosis import Diagnosis
from k8s_troubleshooter.security.sanitize import redact_text, sanitize_object


def export_json(diagnosis: Diagnosis, destination: Path) -> Path:
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(
        json.dumps(sanitize_object(diagnosis.model_dump(mode="json")), indent=2),
        encoding="utf-8",
    )
    return destination


def export_markdown(diagnosis: Diagnosis, destination: Path) -> Path:
    lines = [
        f"# Diagnosis: {diagnosis.resource_type}/{diagnosis.resource_name}",
        "",
        f"- Incident ID: `{diagnosis.incident_id}`",
        f"- Timestamp: `{diagnosis.timestamp.isoformat()}`",
        f"- Context: `{diagnosis.cluster_context or 'unknown'}`",
        f"- Namespace: `{diagnosis.namespace}`",
        f"- Severity: **{diagnosis.severity.value}**",
        f"- Observed status: {diagnosis.observed_status}",
        f"- Summary: {diagnosis.summary}",
        "",
        "## Confirmed evidence",
    ]
    for evidence in diagnosis.confirmed_evidence:
        lines.append(f"- **{evidence.source}**: {evidence.observation}")
    lines.extend(["", "## Findings"])
    for finding in diagnosis.findings:
        lines.append(f"### {finding.rule_id}: {finding.summary}")
        lines.append(f"- Category: {finding.category}")
        lines.append(f"- Severity: {finding.severity.value}")
    lines.extend(["", "## Recommended read-only commands"])
    lines.extend(f"- ```{command}```" for command in diagnosis.recommended_commands)
    lines.extend(["", "## Potential remediation"])
    lines.extend(f"- {item}" for item in diagnosis.potential_remediation)
    lines.extend(["", "## Verification steps"])
    lines.extend(f"- {item}" for item in diagnosis.verification_steps)
    lines.extend(["", f"Remediation status: {diagnosis.remediation_risk}"])
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(redact_text("\n".join(lines)), encoding="utf-8")
    return destination
