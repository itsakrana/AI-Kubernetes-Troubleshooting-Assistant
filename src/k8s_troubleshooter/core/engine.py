import uuid
from typing import Any

from k8s_troubleshooter.analyzers.rules import RULES
from k8s_troubleshooter.collectors.kubernetes import KubernetesCollector
from k8s_troubleshooter.models.diagnosis import Diagnosis, Evidence, Finding, Severity
from k8s_troubleshooter.security.sanitize import redact_text


class DiagnosticEngine:
    def __init__(self, collector: KubernetesCollector | None = None) -> None:
        self.collector = collector or KubernetesCollector()

    def cluster_status(self) -> dict[str, Any]:
        return self.collector.status()

    def list_namespaces(self) -> list[str]:
        return self.collector.list_namespaces()

    def list_pods(self, namespace: str) -> list[dict[str, Any]]:
        return self.collector.list_pods(namespace)

    def diagnose_pod(self, namespace: str, name: str) -> Diagnosis:
        pod = self.collector.get_pod(namespace, name)
        events = [
            event
            for event in self.collector.get_events(namespace)
            if event.get("involved_object", {}).get("name") == name
        ]
        pod["namespace"] = namespace
        pod["name"] = name
        pod["deletion_timestamp"] = None

        findings = []
        for rule in RULES:
            findings.extend(rule({"pod": pod, "events": events}))
        log_evidence: list[Evidence] = []
        missing_evidence: list[str] = []
        for container in pod.get("container_statuses", []):
            for previous in (False, True) if container.get("restart_count", 0) else (False,):
                source = (
                    f"previous logs for container {container['name']}"
                    if previous
                    else f"current logs for container {container['name']}"
                )
                try:
                    logs = self.collector.get_pod_logs(
                        namespace,
                        name,
                        container=container["name"],
                        previous=previous,
                        tail_lines=200,
                    )
                except Exception:
                    missing_evidence.append(f"{source} unavailable")
                else:
                    sanitized_logs = redact_text(logs, max_chars=6000)
                    if sanitized_logs.strip():
                        log_evidence.append(
                            Evidence(
                                source=source,
                                observation="Bounded container logs collected and sanitized",
                                details={"logs": sanitized_logs},
                            )
                        )

        waiting_reasons = [
            item.get("state", {}).get("reason")
            for item in pod.get("container_statuses", [])
            if (item.get("state") or {}).get("name") == "waiting"
            and (item.get("state") or {}).get("reason")
        ]
        restarting = any(
            item.get("restart_count", 0) >= 2
            and (item.get("last_state") or {}).get("name") == "terminated"
            and (item.get("last_state") or {}).get("exit_code", 0) != 0
            and (item.get("last_state") or {}).get("reason") != "StartError"
            for item in pod.get("container_statuses", [])
        )
        current_status = (
            waiting_reasons[0]
            if waiting_reasons
            else "Restart loop"
            if restarting
            else pod.get("reason") or pod.get("phase") or "Unknown"
        )
        observed = redact_text(str(current_status), max_chars=500)
        confirmed = [
            Evidence(
                source=f"pod/{name}",
                observation=f"Pod observed in phase {pod.get('phase')}",
                details={
                    "restart_count": pod.get("restart_count", 0),
                    "container_statuses": pod.get("container_statuses", []),
                },
            )
        ]
        confirmed.extend(log_evidence)

        severity = Severity.LOW
        if findings:
            ranks = {
                Severity.CRITICAL: 4,
                Severity.HIGH: 3,
                Severity.MEDIUM: 2,
                Severity.LOW: 1,
            }
            severity = max((finding.severity for finding in findings), key=ranks.get)

        category = findings[0].category if findings else "Healthy or insufficient evidence"
        return Diagnosis(
            incident_id=str(uuid.uuid4()),
            cluster_context=self.collector.current_context(),
            namespace=namespace,
            resource_name=name,
            resource_type="Pod",
            category=category,
            severity=severity,
            observed_status=observed,
            summary=findings[0].summary if findings else "No deterministic finding detected",
            confirmed_evidence=confirmed,
            findings=findings,
            missing_evidence=missing_evidence
            + (
                []
                if findings
                else ["No matching warning evidence or unhealthy container state was observed"]
            ),
            recommended_commands=sorted(
                {command for finding in findings for command in finding.investigation_commands}
            ),
            potential_remediation=[
                action for finding in findings for action in finding.remediation
            ],
            verification_steps=[
                step for finding in findings for step in finding.verification_steps
            ],
        )

    def inspect_service(self, namespace: str, name: str) -> dict[str, Any]:
        result = self.collector.inspect_service_endpoints(namespace, name)
        result["finding"] = (
            "No ready EndpointSlice addresses were found"
            if result["ready_address_count"] == 0
            else "Ready EndpointSlice addresses were found"
        )
        result["likely_causes"] = (
            ["Service selector does not match any Pod labels", "Selected Pods are not Ready"]
            if result["ready_address_count"] == 0
            else []
        )
        result["recommended_commands"] = [
            f"kubectl describe service {name} -n {namespace}",
            f"kubectl get endpointslices -n {namespace} -l kubernetes.io/service-name={name}",
            f"kubectl get pods -n {namespace} --show-labels",
        ]
        return result

    def inspect_pvc(self, namespace: str, name: str) -> dict[str, Any]:
        result = self.collector.inspect_pvc(namespace, name)
        result["finding"] = (
            "PVC is Pending" if result["phase"] == "Pending" else f"PVC phase is {result['phase']}"
        )
        result["likely_causes"] = (
            ["Requested StorageClass is unavailable", "No compatible persistent volume can bind"]
            if result["phase"] == "Pending"
            else []
        )
        result["recommended_commands"] = [
            f"kubectl describe pvc {name} -n {namespace}",
            "kubectl get storageclass",
            f"kubectl get events -n {namespace} --sort-by=.lastTimestamp",
        ]
        return result

    def diagnose_job(self, namespace: str, name: str) -> Diagnosis:
        job = self.collector.get_job(namespace, name)
        events = [
            event
            for event in self.collector.get_events(namespace)
            if event.get("involved_object", {}).get("name") == name
        ]
        failed_condition = next(
            (
                condition
                for condition in job["conditions"]
                if condition["type"] == "Failed" and condition["status"] == "True"
            ),
            None,
        )
        failed = job["failed"] > 0 or failed_condition is not None
        finding = (
            Finding(
                rule_id="JOB-FAILED",
                category="Workload problems",
                severity=Severity.HIGH,
                summary="Job has failed Pods or a Failed=True condition",
                evidence=[
                    Evidence(
                        source=f"job/{name}",
                        observation="Job failure observed from Kubernetes status",
                        details={
                            "failed": job["failed"],
                            "conditions": job["conditions"],
                            "events": events,
                        },
                    )
                ],
                likely_causes=[
                    "Job container exited unsuccessfully",
                    "Job exceeded its backoff limit or active deadline",
                ],
                investigation_commands=[
                    f"kubectl describe job {name} -n {namespace}",
                    f"kubectl get pods -n {namespace} -l job-name={name}",
                    f"kubectl logs job/{name} -n {namespace}",
                ],
                remediation=[
                    "Review the failed Pod logs and Job configuration before changing the template."
                ],
                verification_steps=[
                    "Confirm the Job has succeeded completions and no Failed=True condition."
                ],
            )
            if failed
            else None
        )
        findings = [finding] if finding else []
        return Diagnosis(
            incident_id=str(uuid.uuid4()),
            cluster_context=self.collector.current_context(),
            namespace=namespace,
            resource_name=name,
            resource_type="Job",
            category=finding.category if finding else "Healthy",
            severity=finding.severity if finding else Severity.LOW,
            observed_status="Failed" if failed else "Complete" if job["succeeded"] else "Active",
            summary=finding.summary if finding else "Job has no failure condition",
            confirmed_evidence=[
                Evidence(
                    source=f"job/{name}",
                    observation="Job status collected from Kubernetes",
                    details=job,
                )
            ],
            findings=findings,
            missing_evidence=[] if findings else ["No failed status or failure condition observed"],
            recommended_commands=[
                command for item in findings for command in item.investigation_commands
            ],
            potential_remediation=[action for item in findings for action in item.remediation],
            verification_steps=[step for item in findings for step in item.verification_steps],
        )
