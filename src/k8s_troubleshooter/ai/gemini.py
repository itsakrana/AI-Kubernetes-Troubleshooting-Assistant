from typing import Any

from pydantic import BaseModel, Field

_GEMINI_TIMEOUT_MS = 30_000


class AIHypothesis(BaseModel):
    statement: str
    confidence: str
    evidence: list[str] = Field(default_factory=list)
    missing_evidence: list[str] = Field(default_factory=list)


class AIResponse(BaseModel):
    summary: str
    hypotheses: list[AIHypothesis] = Field(default_factory=list)
    impact: str = "Impact requires cluster-specific evidence"
    investigation_commands: list[str] = Field(default_factory=list)
    potential_fixes: list[str] = Field(default_factory=list)
    remediation_risk: str = "Human approval required"
    verification_steps: list[str] = Field(default_factory=list)
    missing_evidence: list[str] = Field(default_factory=list)


class GeminiAnalyzer:
    def __init__(self, api_key: str | None, model: str, enabled: bool) -> None:
        self.api_key = api_key
        self.model = model
        self.enabled = enabled

    def analyze(self, sanitized_context: dict[str, Any]) -> tuple[AIResponse | None, str]:
        if not self.enabled:
            return None, "local-only"
        if not self.api_key:
            return None, "api-key-not-configured"
        try:
            from google import genai
            from google.genai import types

            client = genai.Client(
                api_key=self.api_key,
                http_options=types.HttpOptions(timeout=_GEMINI_TIMEOUT_MS),
            )
            prompt = (
                "Analyze the supplied Kubernetes evidence. "
                "Do not invent facts, events, states, log entries, exit codes, "
                "or successful remediations. "
                "Separate confirmed observations from hypotheses. "
                "Return only structured JSON."
            )
            response = client.models.generate_content(
                model=self.model,
                contents=f"{prompt}\nEvidence:\n{sanitized_context}",
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=AIResponse,
                    temperature=0,
                ),
            )
            return AIResponse.model_validate_json(response.text), "gemini"
        except Exception as exc:
            message = str(exc).lower()
            if "429" in message or "quota" in message or "resource exhausted" in message:
                return None, "quota-or-rate-limit"
            exception_name = type(exc).__name__.lower()
            if (
                "timeout" in message
                or "timed out" in message
                or "deadline" in message
                or "timeout" in exception_name
            ):
                return None, "timeout"
            return None, "gemini-error"
