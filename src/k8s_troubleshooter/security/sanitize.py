import re
from typing import Any

_SENSITIVE_KEYS = re.compile(
    r"(api[-_]?key|bearer|token|password|passwd|secret|credential|authorization|client[-_]?secret)",
    re.IGNORECASE,
)
_SECRET_VALUE = re.compile(
    r"(?i)(bearer\s+[A-Za-z0-9._~+/=-]+|"
    r"(?:api[_-]?key|token|password|secret)[=:]\s*[^\s,]+)"
)


def redact_text(text: str, max_chars: int | None = None) -> str:
    if not isinstance(text, str):
        return ""
    redacted = _SECRET_VALUE.sub("[REDACTED]", text)
    if max_chars is not None:
        redacted = redacted[:max_chars]
    return redacted


def sanitize_object(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            str(key): "[REDACTED]" if _SENSITIVE_KEYS.search(str(key)) else sanitize_object(item)
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [sanitize_object(item) for item in value]
    if isinstance(value, str):
        return redact_text(value)
    return value
