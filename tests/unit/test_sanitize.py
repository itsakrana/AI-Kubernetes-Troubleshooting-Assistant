from k8s_troubleshooter.security.sanitize import redact_text, sanitize_object


def test_redact_bearer_and_password_text() -> None:
    text = "Authorization: Bearer super-secret; password=hidden"
    redacted = redact_text(text)
    assert "super-secret" not in redacted
    assert "hidden" not in redacted
    assert "[REDACTED]" in redacted


def test_sanitize_sensitive_mapping_keys() -> None:
    data = {"api_key": "abc", "pod": {"name": "demo", "password": "x"}}  # noqa: S105
    result = sanitize_object(data)
    assert result["api_key"] == "[REDACTED]"
    assert result["pod"]["password"] == "[REDACTED]"
