# Security

- The application binds to `127.0.0.1` by default.
- Kubernetes operations are read-only: no apply, delete, patch, scale, exec, drain, cordon, or rollout mutation.
- The optional RBAC manifest grants get/list/watch only.
- Secret contents are not collected. ConfigMap values are not collected unless required for a future, explicitly scoped feature.
- API keys, bearer tokens, passwords, credentials, and common secret-bearing environment values are redacted.
- Gemini is disabled unless explicitly enabled and only a bounded sanitized diagnosis context is sent.
- All reports are written locally under `artifacts/`.
