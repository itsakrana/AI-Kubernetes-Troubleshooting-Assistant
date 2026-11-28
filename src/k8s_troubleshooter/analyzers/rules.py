from collections.abc import Callable
from typing import Any

from k8s_troubleshooter.models.diagnosis import Evidence, Finding, Severity

Rule = Callable[[dict[str, Any]], Finding | None]


def pod_waiting_rules(context: dict[str, Any]) -> list[Finding]:
    findings: list[Finding] = []
    pod = context["pod"]
    for status in pod.get("container_statuses", []):
        state = status.get("state") or {}
        if state.get("name") == "waiting":
            reason = state.get("reason")
            if reason in {
                "CrashLoopBackOff",
                "ImagePullBackOff",
                "ErrImagePull",
                "CreateContainerConfigError",
                "CreateContainerError",
                "RunContainerError",
                "ContainerCreating",
            }:
                category = "Pod and container problems"
                severity = (
                    Severity.HIGH
                    if reason in {"CrashLoopBackOff", "ImagePullBackOff", "ErrImagePull"}
                    else Severity.MEDIUM
                )
                summary = f"Container is waiting with {reason}"
                evidence = Evidence(
                    source=f"pod/{pod['name']}",
                    observation=f"Container {status['name']} has waiting reason {reason}",
                    details={
                        "container": status["name"],
                        "reason": reason,
                        "message": state.get("message"),
                    },
                )
                findings.append(
                    Finding(
                        rule_id=f"POD-{reason.upper()}",
                        category=category,
                        severity=severity,
                        summary=summary,
                        evidence=[evidence],
                        likely_causes=self_waiting_causes(reason),
                        investigation_commands=[
                            f"kubectl describe pod {pod['name']} -n {pod['namespace']}",
                            f"kubectl get events -n {pod['namespace']} --sort-by=.lastTimestamp",
                        ],
                        remediation=[
                            "Review the confirmed state and apply a targeted manifest "
                            "correction only after approval."
                        ],
                        verification_steps=[
                            "Confirm the Pod phase becomes Running and all containers "
                            "report Ready=True."
                        ],
                    )
                )
    return findings


def self_waiting_causes(reason: str) -> list[str]:
    return {
        "CrashLoopBackOff": [
            "Application process repeatedly exits",
            "Startup command or entrypoint fails",
        ],
        "ImagePullBackOff": [
            "Image name or tag is invalid",
            "Registry authentication or network access is unavailable",
        ],
        "ErrImagePull": [
            "Image cannot be resolved or pulled",
            "Registry authentication or network access is unavailable",
        ],
        "CreateContainerConfigError": [
            "A referenced ConfigMap or Secret is missing or incompatible"
        ],
        "CreateContainerError": ["Container runtime cannot create or start the container"],
        "RunContainerError": ["Container runtime could not start the configured command"],
        "ContainerCreating": [
            "Image pull, volume mount, or container runtime setup is still in progress"
        ],
    }.get(reason, ["Container state requires further evidence"])


def terminated_container_rules(context: dict[str, Any]) -> list[Finding]:
    findings: list[Finding] = []
    pod = context["pod"]
    for status in pod.get("container_statuses", []):
        last = status.get("last_state") or {}
        if last.get("name") == "terminated":
            exit_code = last.get("exit_code")
            reason = last.get("reason")
            if reason == "OOMKilled" or (isinstance(exit_code, int) and exit_code != 0):
                oom = reason == "OOMKilled"
                restart_loop = not oom and status.get("restart_count", 0) >= 2
                if last.get("reason") == "StartError":
                    continue
                summary = (
                    "Container was OOM-killed"
                    if oom
                    else (
                        f"Container repeatedly exited (restart count {status['restart_count']})"
                        if restart_loop
                        else f"Container exited with code {exit_code}"
                    )
                )
                findings.append(
                    Finding(
                        rule_id=(
                            "CONTAINER-OOMKILLED"
                            if oom
                            else "POD-RESTART-LOOP"
                            if restart_loop
                            else "CONTAINER-NONZERO-EXIT"
                        ),
                        category="Pod and container problems",
                        severity=Severity.HIGH if oom or restart_loop else Severity.MEDIUM,
                        summary=summary,
                        evidence=[
                            Evidence(
                                source=f"pod/{pod['name']}",
                                observation=summary,
                                details={
                                    "container": status["name"],
                                    "exit_code": exit_code,
                                    "reason": reason,
                                },
                            )
                        ],
                        likely_causes=["The container exceeded its memory limit"]
                        if oom
                        else [
                            "Application process repeatedly exits"
                            if restart_loop
                            else "Application startup or runtime failure",
                            "Inspect previous logs for the failing startup or runtime operation",
                        ],
                        investigation_commands=[
                            f"kubectl logs {pod['name']} -n {pod['namespace']} "
                            f"-c {status['name']} --previous",
                            f"kubectl describe pod {pod['name']} -n {pod['namespace']}",
                        ],
                        remediation=["Investigate memory usage and set a justified limit"]
                        if oom
                        else ["Inspect previous logs and application configuration"],
                        verification_steps=[
                            "Review the next container instance and confirm "
                            "its restart and Ready state."
                        ],
                    )
                )
    return findings


def pending_rules(context: dict[str, Any]) -> list[Finding]:
    pod = context["pod"]
    if pod.get("phase") != "Pending":
        return []
    events = context.get("events", [])
    messages = " ".join(str(event.get("message", "")) for event in events)
    causes: list[str] = []
    if "Insufficient cpu" in messages:
        causes.append("Insufficient CPU")
    if "Insufficient memory" in messages:
        causes.append("Insufficient memory on eligible nodes")
    if "didn't match Pod's node affinity/selector" in messages:
        causes.append("Node selector mismatch")
    elif "node(s) didn't match Pod's node affinity" in messages:
        causes.append("Pod affinity requirements do not match available nodes")
    elif "didn't match Pod's node affinity" in messages:
        causes.append("Node affinity mismatch")
    if "node(s) didn't have free ports" in messages:
        causes.append("Host-port scheduling restriction")
    if "node(s) had untolerated taint" in messages:
        causes.append("Required toleration is missing")
    if "node(s) didn't match the pod's node affinity" in messages:
        causes.append("Node affinity mismatch")
    if "node(s) didn't match node selector" in messages:
        causes.append("Node selector mismatch")
    if not causes:
        causes = ["The scheduler did not find a node compatible with the Pod"]
    evidence = Evidence(
        source=f"pod/{pod['name']}",
        observation="Pod remains in Pending phase",
        details={
            "event_messages": [event.get("message") for event in events if event.get("message")]
        },
    )
    return [
        Finding(
            rule_id="POD-PENDING",
            category="Scheduling problems",
            severity=Severity.HIGH,
            summary="Pod is Pending and has not been scheduled",
            evidence=[evidence],
            likely_causes=causes,
            investigation_commands=[
                f"kubectl describe pod {pod['name']} -n {pod['namespace']}",
                f"kubectl get events -n {pod['namespace']} --sort-by=.lastTimestamp",
                "kubectl get nodes -o wide",
                "kubectl describe nodes",
            ],
            remediation=[
                "Review node capacity, selectors, affinity, taints, and tolerations "
                "before proposing a correction."
            ],
            verification_steps=[
                "Confirm the Pod is assigned a node and transitions out of Pending."
            ],
        )
    ]


def termination_rules(context: dict[str, Any]) -> list[Finding]:
    pod = context["pod"]
    if pod.get("reason") == "Terminating" or pod.get("deletion_timestamp"):
        return [
            Finding(
                rule_id="POD-TERMINATING-STUCK",
                category="Pod and container problems",
                severity=Severity.MEDIUM,
                summary="Pod is stuck terminating",
                evidence=[
                    Evidence(
                        source=f"pod/{pod['name']}", observation="Pod remains in terminating state"
                    )
                ],
                likely_causes=[
                    "A finalizer is preventing removal",
                    "A preStop hook or termination process is slow",
                ],
                investigation_commands=[
                    f"kubectl describe pod {pod['name']} -n {pod['namespace']}",
                    f"kubectl get pod {pod['name']} -n {pod['namespace']} -o yaml",
                ],
                remediation=[
                    "Inspect finalizers and termination hooks; do not force-delete "
                    "unless ownership and risk are understood."
                ],
                verification_steps=[
                    "Confirm the Pod is deleted or transitions to an expected terminal state."
                ],
            )
        ]
    return []


def probe_rules(context: dict[str, Any]) -> list[Finding]:
    pod = context["pod"]
    event_messages = " ".join(str(event.get("message", "")) for event in context.get("events", []))
    if "probe" not in event_messages.lower():
        return []
    return [
        Finding(
            rule_id="POD-PROBE-FAILURE",
            category="Health check problems",
            severity=Severity.HIGH,
            summary="Kubernetes probe is repeatedly failing",
            evidence=[
                Evidence(
                    source=f"pod/{pod['name']}",
                    observation="Probe-related warning event observed",
                    details={
                        "event_messages": [
                            event.get("message")
                            for event in context.get("events", [])
                            if "probe" in str(event.get("message", "")).lower()
                        ]
                    },
                )
            ],
            likely_causes=[
                "Incorrect probe path or port",
                "Application is slow or unhealthy",
                "Probe timing is too aggressive",
            ],
            investigation_commands=[
                f"kubectl describe pod {pod['name']} -n {pod['namespace']}",
                f"kubectl get pod {pod['name']} -n {pod['namespace']} -o yaml",
                f"kubectl logs {pod['name']} -n {pod['namespace']} --all-containers",
            ],
            remediation=[
                "Verify probe path, port, timing, and application readiness "
                "before changing workload configuration."
            ],
            verification_steps=["Confirm repeated probe warnings stop and readiness becomes true."],
        )
    ]


RULES: tuple[Rule, ...] = (
    pod_waiting_rules,
    terminated_container_rules,
    pending_rules,
    termination_rules,
    probe_rules,
)
