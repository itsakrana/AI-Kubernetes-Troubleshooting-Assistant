from dataclasses import dataclass
from typing import Any

from kubernetes import client, config
from kubernetes.client.rest import ApiException


@dataclass
class CollectionError:
    kind: str
    message: str


class KubernetesCollector:
    def __init__(self, context: str | None = None) -> None:
        self.context = context
        self._configured = False
        self.core: client.CoreV1Api | None = None
        self.apps: client.AppsV1Api | None = None
        self.batch: client.BatchV1Api | None = None
        self.discovery: client.DiscoveryV1Api | None = None

    def configure(self) -> None:
        try:
            if self.context:
                config.load_kube_config(context=self.context)
            else:
                config.load_kube_config()
        except config.ConfigException:
            config.load_incluster_config()
        self.core = client.CoreV1Api()
        self.apps = client.AppsV1Api()
        self.batch = client.BatchV1Api()
        self.discovery = client.DiscoveryV1Api()
        self._configured = True

    def current_context(self) -> str | None:
        if not self.context:
            try:
                return config.list_kube_config_contexts()[1].get("name")
            except (config.ConfigException, Exception):
                return None
        return self.context

    def status(self) -> dict[str, Any]:
        try:
            if not self._configured:
                self.configure()
            assert self.core is not None
            namespaces = self.core.list_namespace(limit=20)
            nodes = self.core.list_node(limit=100)
            return {
                "reachable": True,
                "context": self.current_context(),
                "namespace_count": len(namespaces.items),
                "node_count": len(nodes.items),
                "nodes": [
                    {
                        "name": node.metadata.name,
                        "ready": any(
                            condition.type == "Ready" and condition.status == "True"
                            for condition in (node.status.conditions or [])
                        ),
                        "conditions": [
                            {
                                "type": condition.type,
                                "status": condition.status,
                                "reason": condition.reason,
                            }
                            for condition in (node.status.conditions or [])
                        ],
                    }
                    for node in nodes.items
                ],
            }
        except ApiException as exc:
            if exc.status == 401:
                kind = "authentication_failure"
            elif exc.status == 403:
                kind = "permission_denied"
            else:
                kind = "kubernetes_api_error"
            return {
                "reachable": False,
                "context": self.current_context(),
                "error": {"kind": kind, "message": str(exc)},
            }
        except Exception as exc:
            return {
                "reachable": False,
                "context": self.current_context(),
                "error": {"kind": "cluster_unavailable", "message": str(exc)},
            }

    def list_namespaces(self) -> list[str]:
        if not self._configured:
            self.configure()
        assert self.core is not None
        return [item.metadata.name for item in self.core.list_namespace().items]

    def list_pods(self, namespace: str) -> list[dict[str, Any]]:
        if not self._configured:
            self.configure()
        assert self.core is not None
        pods = self.core.list_namespaced_pod(namespace=namespace, limit=500)
        return [self.pod_summary(pod) for pod in pods.items]

    def pod_summary(self, pod: Any) -> dict[str, Any]:
        statuses = pod.status.container_statuses or []
        return {
            "name": pod.metadata.name,
            "namespace": pod.metadata.namespace,
            "phase": pod.status.phase,
            "reason": pod.status.reason,
            "restart_count": sum(status.restart_count or 0 for status in statuses),
            "container_statuses": [
                {
                    "name": status.name,
                    "ready": status.ready,
                    "restart_count": status.restart_count or 0,
                    "state": self._container_state(status.state),
                    "last_state": self._container_state(status.last_state),
                }
                for status in statuses
            ],
            "owner": next(
                (
                    {"kind": ref.kind, "name": ref.name}
                    for ref in (pod.metadata.owner_references or [])
                    if ref.controller
                ),
                None,
            ),
        }

    def get_pod(self, namespace: str, name: str) -> dict[str, Any]:
        if not self._configured:
            self.configure()
        assert self.core is not None
        pod = self.core.read_namespaced_pod(name=name, namespace=namespace)
        result = self.pod_summary(pod)
        result["spec"] = {
            "node_name": pod.spec.node_name,
            "node_selector": pod.spec.node_selector,
            "affinity": pod.spec.affinity.to_dict() if pod.spec.affinity else None,
            "tolerations": [item.to_dict() for item in (pod.spec.tolerations or [])],
            "containers": [
                {
                    "name": container.name,
                    "image": container.image,
                    "command": container.command,
                    "args": container.args,
                    "ports": [port.to_dict() for port in (container.ports or [])],
                    "resources": container.resources.to_dict() if container.resources else {},
                    "readiness_probe": container.readiness_probe.to_dict()
                    if container.readiness_probe
                    else None,
                    "liveness_probe": container.liveness_probe.to_dict()
                    if container.liveness_probe
                    else None,
                    "startup_probe": container.startup_probe.to_dict()
                    if container.startup_probe
                    else None,
                }
                for container in pod.spec.containers
            ],
            "init_containers": [
                container.to_dict() for container in (pod.spec.init_containers or [])
            ],
            "volumes": [volume.to_dict() for volume in (pod.spec.volumes or [])],
        }
        return result

    def get_pod_logs(
        self,
        namespace: str,
        name: str,
        container: str | None = None,
        previous: bool = False,
        tail_lines: int = 200,
    ) -> str:
        if not self._configured:
            self.configure()
        assert self.core is not None
        return self.core.read_namespaced_pod_log(
            name=name,
            namespace=namespace,
            container=container,
            previous=previous,
            tail_lines=tail_lines,
            timestamps=True,
            limit_bytes=512 * 1024,
        )

    def get_events(self, namespace: str, limit: int = 100) -> list[dict[str, Any]]:
        if not self._configured:
            self.configure()
        assert self.core is not None
        events = self.core.list_namespaced_event(namespace=namespace, limit=limit)
        return [
            {
                "type": event.type,
                "reason": event.reason,
                "message": event.message,
                "count": event.count,
                "involved_object": {
                    "kind": event.involved_object.kind,
                    "name": event.involved_object.name,
                },
                "first_timestamp": str(event.first_timestamp),
                "last_timestamp": str(event.last_timestamp),
            }
            for event in events.items
        ]

    def get_node_conditions(self) -> list[dict[str, Any]]:
        if not self._configured:
            self.configure()
        assert self.core is not None
        nodes = self.core.list_node(limit=100)
        return [
            {
                "name": node.metadata.name,
                "conditions": [
                    {
                        "type": condition.type,
                        "status": condition.status,
                        "reason": condition.reason,
                        "message": condition.message,
                    }
                    for condition in (node.status.conditions or [])
                ],
            }
            for node in nodes.items
        ]

    def inspect_pvc(self, namespace: str, name: str) -> dict[str, Any]:
        if not self._configured:
            self.configure()
        assert self.core is not None
        pvc = self.core.read_namespaced_persistent_volume_claim(name=name, namespace=namespace)
        return {
            "name": pvc.metadata.name,
            "phase": pvc.status.phase,
            "volume_name": pvc.spec.volume_name,
            "storage_class": pvc.spec.storage_class_name,
            "conditions": [condition.to_dict() for condition in (pvc.status.conditions or [])],
        }

    def get_job(self, namespace: str, name: str) -> dict[str, Any]:
        if not self._configured:
            self.configure()
        assert self.batch is not None
        job = self.batch.read_namespaced_job(name=name, namespace=namespace)
        conditions = [
            {
                "type": condition.type,
                "status": condition.status,
                "reason": condition.reason,
                "message": condition.message,
            }
            for condition in (job.status.conditions or [])
        ]
        return {
            "name": job.metadata.name,
            "namespace": job.metadata.namespace,
            "active": job.status.active or 0,
            "succeeded": job.status.succeeded or 0,
            "failed": job.status.failed or 0,
            "conditions": conditions,
        }

    def inspect_service_endpoints(self, namespace: str, name: str) -> dict[str, Any]:
        if not self._configured:
            self.configure()
        assert self.core is not None
        assert self.discovery is not None
        service = self.core.read_namespaced_service(name=name, namespace=namespace)
        slices = self.discovery.list_namespaced_endpoint_slice(namespace=namespace)
        matching = [
            item
            for item in slices.items
            if item.metadata.labels
            and item.metadata.labels.get("kubernetes.io/service-name") == name
        ]
        ready_addresses = sum(
            sum(
                1
                for endpoint in (item.endpoints or [])
                if endpoint.conditions and endpoint.conditions.ready is True
            )
            for item in matching
        )
        return {
            "name": service.metadata.name,
            "selector": service.spec.selector,
            "ports": [port.to_dict() for port in (service.spec.ports or [])],
            "endpoint_slice_count": len(matching),
            "ready_address_count": ready_addresses,
        }

    @staticmethod
    def _container_state(state: Any) -> dict[str, Any] | None:
        if state is None:
            return None
        for name in ("running", "waiting", "terminated"):
            value = getattr(state, name, None)
            if value is not None:
                result = value.to_dict()
                return {"name": name, **result}
        return None
