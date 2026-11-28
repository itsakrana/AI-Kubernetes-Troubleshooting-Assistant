import sys

from mcp.server.fastmcp import FastMCP

from k8s_troubleshooter.core.engine import DiagnosticEngine
from k8s_troubleshooter.security.sanitize import redact_text, sanitize_object

mcp = FastMCP("k8s-troubleshooter")
engine = DiagnosticEngine()


@mcp.tool()
def get_cluster_status() -> dict:
    """Get a bounded read-only Kubernetes cluster status."""
    return sanitize_object(engine.cluster_status())


@mcp.tool()
def list_namespaces() -> dict:
    """List namespaces available to the configured Kubernetes identity."""
    return {"namespaces": engine.list_namespaces()}


@mcp.tool()
def list_pods(namespace: str = "default") -> dict:
    """List a bounded pod summary for one namespace."""
    return sanitize_object({"namespace": namespace, "pods": engine.list_pods(namespace)})


@mcp.tool()
def get_pod_details(namespace: str, pod_name: str) -> dict:
    """Read read-only details for one Pod."""
    return sanitize_object(engine.collector.get_pod(namespace, pod_name))


@mcp.tool()
def get_pod_logs(
    namespace: str, pod_name: str, container: str | None = None, tail_lines: int = 200
) -> dict:
    """Read bounded current logs for one Pod."""
    tail_lines = max(1, min(tail_lines, 2000))
    text = engine.collector.get_pod_logs(namespace, pod_name, container, False, tail_lines)
    return {"logs": redact_text(text, max_chars=512 * 1024)}


@mcp.tool()
def get_previous_pod_logs(
    namespace: str, pod_name: str, container: str | None = None, tail_lines: int = 200
) -> dict:
    """Read bounded previous logs for one Pod."""
    tail_lines = max(1, min(tail_lines, 2000))
    text = engine.collector.get_pod_logs(namespace, pod_name, container, True, tail_lines)
    return {"logs": redact_text(text, max_chars=512 * 1024)}


@mcp.tool()
def get_recent_events(namespace: str, limit: int = 100) -> dict:
    """Get recent namespaced Kubernetes events."""
    return sanitize_object(
        {"events": engine.collector.get_events(namespace, max(1, min(limit, 500)))}
    )


@mcp.tool()
def diagnose_pod(namespace: str, pod_name: str) -> dict:
    """Run deterministic read-only diagnosis for one Pod."""
    return sanitize_object(engine.diagnose_pod(namespace, pod_name).model_dump(mode="json"))


@mcp.tool()
def inspect_service_endpoints(namespace: str, service_name: str) -> dict:
    """Inspect read-only Service selector and EndpointSlice readiness."""
    return sanitize_object(engine.collector.inspect_service_endpoints(namespace, service_name))


@mcp.tool()
def inspect_pvc(namespace: str, pvc_name: str) -> dict:
    """Inspect read-only PVC status and storage class metadata."""
    return sanitize_object(engine.collector.inspect_pvc(namespace, pvc_name))


@mcp.tool()
def inspect_node_conditions() -> dict:
    """Inspect bounded node conditions."""
    return sanitize_object({"nodes": engine.collector.get_node_conditions()})


def serve() -> None:
    print("Starting read-only MCP server on STDIO", file=sys.stderr)
    mcp.run(transport="stdio")


if __name__ == "__main__":
    serve()
