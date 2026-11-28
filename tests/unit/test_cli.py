
from pathlib import Path
from types import SimpleNamespace

from typer.testing import CliRunner

from k8s_troubleshooter.cli import app as cli_module

runner = CliRunner()


def test_scenario_list_displays_supported_scenarios() -> None:
    result = runner.invoke(cli_module.app, ["scenarios", "list"])

    assert result.exit_code == 0
    assert "crashloop" in result.stdout
    assert "jobs" in result.stdout


def test_scenario_run_applies_only_allowlisted_lab_manifests(
    monkeypatch,
) -> None:
    calls = []

    def fake_run(command, **kwargs):
        calls.append((command, kwargs))
        return SimpleNamespace(stdout="applied\n")

    monkeypatch.setattr(cli_module.subprocess, "run", fake_run)

    result = runner.invoke(
        cli_module.app,
        ["scenarios", "run", "crashloop"],
    )

    assert result.exit_code == 0
    assert len(calls) == 2

    for command, kwargs in calls:
        assert command[:4] == [
            "kubectl",
            "--context",
            "k3d-ai-k8s-troubleshooter",
            "apply",
        ]
        assert kwargs["check"] is True
        assert kwargs["timeout"] == 60

    # Verify the namespace manifest path (Windows and Linux compatible).
    assert Path(calls[0][0][-1]).parts[-3:] == (
        "k8s",
        "lab",
        "namespace.yaml",
    )

    # Verify the scenario manifest path (Windows and Linux compatible).
    assert Path(calls[1][0][-1]).parts[-4:] == (
        "k8s",
        "lab",
        "crashloop",
        "pod.yaml",
    )


def test_scenario_run_rejects_unknown_scenario_without_applying(
    monkeypatch,
) -> None:
    def unexpected_run(*args, **kwargs):
        raise AssertionError(
            "kubectl must not run for an unknown scenario"
        )

    monkeypatch.setattr(
        cli_module.subprocess,
        "run",
        unexpected_run,
    )

    result = runner.invoke(
        cli_module.app,
        ["scenarios", "run", "arbitrary"],
    )

    assert result.exit_code != 0
    assert "Unknown scenario" in result.output
