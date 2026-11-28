# Architecture

```mermaid
flowchart LR
  K8s[Kubernetes Cluster] --> C[Diagnostic Collectors]
  C --> R[Rule-Based Analysis Engine]
  R --> S[Evidence Sanitization]
  S --> G[Optional Gemini Analysis]
  G --> D[Structured Diagnosis]
  D --> W[Web Dashboard]
  D --> CLI[Typer CLI]
  D --> MCP[Read-only MCP Server]
  D --> Reports[JSON and Markdown Reports]
```

The FastAPI application, CLI, and MCP server share `DiagnosticEngine` and `KubernetesCollector`. Gemini receives only sanitized, bounded evidence and never receives Kubernetes Secret values.
