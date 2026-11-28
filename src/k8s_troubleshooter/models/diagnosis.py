from datetime import UTC, datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class Severity(str, Enum):
    CRITICAL = "Critical"
    HIGH = "High"
    MEDIUM = "Medium"
    LOW = "Low"


class Evidence(BaseModel):
    source: str
    observation: str
    details: dict[str, Any] = Field(default_factory=dict)


class Hypothesis(BaseModel):
    statement: str
    confidence: str
    evidence: list[str] = Field(default_factory=list)
    missing_evidence: list[str] = Field(default_factory=list)


class Finding(BaseModel):
    rule_id: str
    category: str
    severity: Severity
    summary: str
    evidence: list[Evidence] = Field(default_factory=list)
    likely_causes: list[str] = Field(default_factory=list)
    investigation_commands: list[str] = Field(default_factory=list)
    remediation: list[str] = Field(default_factory=list)
    remediation_risk: str = "Human review required"
    verification_steps: list[str] = Field(default_factory=list)


class Diagnosis(BaseModel):
    incident_id: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))
    cluster_context: str | None
    namespace: str
    resource_name: str
    resource_type: str
    category: str
    severity: Severity
    observed_status: str
    summary: str
    confirmed_evidence: list[Evidence] = Field(default_factory=list)
    findings: list[Finding] = Field(default_factory=list)
    likely_hypotheses: list[Hypothesis] = Field(default_factory=list)
    missing_evidence: list[str] = Field(default_factory=list)
    recommended_commands: list[str] = Field(default_factory=list)
    potential_remediation: list[str] = Field(default_factory=list)
    remediation_risk: str = "No remediation is automatically executed"
    verification_steps: list[str] = Field(default_factory=list)
    ai_model: str | None = None
    ai_status: str = "local-only"
