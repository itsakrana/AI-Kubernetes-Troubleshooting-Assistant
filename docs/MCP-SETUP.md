# MCP Setup

Start the local STDIO server:

```powershell
.\.venv\Scripts\python.exe -m k8s_troubleshooter.mcp.server
```

The server exposes read-only cluster status, namespace, Pod, log, event, diagnosis, Service, PVC, and node tools. It performs no shell or Kubernetes mutation.

Register the command with the MCP configuration supported by your GitHub Copilot CLI build. Use the repository virtual-environment interpreter and this module as the STDIO command. Keep STDIO stderr-only for diagnostic messages.
