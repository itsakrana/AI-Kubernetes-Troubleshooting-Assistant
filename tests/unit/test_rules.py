from k8s_troubleshooter.analyzers.rules import (
    pending_rules,
    pod_waiting_rules,
    probe_rules,
    terminated_container_rules,
)


def test_crashloop_rule() -> None:
    pod = {
        "name": "demo",
        "namespace": "default",
        "phase": "Running",
        "container_statuses": [
            {
                "name": "app",
                "state": {"name": "waiting", "reason": "CrashLoopBackOff", "message": "back-off"},
                "last_state": None,
            }
        ],
    }
    findings = pod_waiting_rules({"pod": pod, "events": []})
    assert findings[0].rule_id == "POD-CRASHLOOPBACKOFF"


def test_oom_rule() -> None:
    pod = {
        "name": "demo",
        "namespace": "default",
        "container_statuses": [
            {
                "name": "app",
                "state": None,
                "last_state": {"name": "terminated", "reason": "OOMKilled", "exit_code": 137},
            }
        ],
    }
    findings = terminated_container_rules({"pod": pod, "events": []})
    assert findings[0].rule_id == "CONTAINER-OOMKILLED"
    assert findings[0].evidence[0].details["exit_code"] == 137


def test_repeated_nonzero_exits_are_restart_loop() -> None:
    pod = {
        "name": "demo",
        "namespace": "default",
        "container_statuses": [
            {
                "name": "app",
                "restart_count": 3,
                "state": {"name": "terminated", "exit_code": 1, "reason": "Error"},
                "last_state": {"name": "terminated", "exit_code": 1, "reason": "Error"},
            }
        ],
    }
    findings = terminated_container_rules({"pod": pod, "events": []})
    assert findings[0].rule_id == "POD-RESTART-LOOP"
    assert findings[0].severity.value == "High"


def test_pending_rule_uses_scheduler_events() -> None:
    pod = {"name": "demo", "namespace": "default", "phase": "Pending", "container_statuses": []}
    findings = pending_rules(
        {
            "pod": pod,
            "events": [{"message": "0/1 nodes are available: 1 Insufficient cpu"}],
        }
    )
    assert findings[0].rule_id == "POD-PENDING"
    assert "Insufficient CPU" in findings[0].likely_causes


def test_probe_rule() -> None:
    pod = {"name": "demo", "namespace": "default", "phase": "Running", "container_statuses": []}
    findings = probe_rules(
        {
            "pod": pod,
            "events": [{"message": "Readiness probe failed: HTTP probe failed"}],
        }
    )
    assert findings[0].rule_id == "POD-PROBE-FAILURE"
