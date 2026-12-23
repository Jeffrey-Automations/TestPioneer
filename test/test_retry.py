"""``retry``: a failed step is tried again, and one that passes then is marked as flaky."""
from __future__ import annotations

import json
import xml.etree.ElementTree as ElementTree
from pathlib import Path

import pytest

from test_pioneer import RunOptions, execute_yaml
from test_pioneer.cli import main
from test_pioneer.runner import registry
from test_pioneer.runner.adapter import ModuleRunner
from test_pioneer.utils.exception.exceptions import YamlException

# Fails as often as its script says, and counts its calls beside the script.
FLAKY_RUNNER = '''
import json, sys
from pathlib import Path
script = Path(sys.argv[2])
count = script.with_suffix(".count")
calls = int(count.read_text()) + 1 if count.exists() else 1
count.write_text(str(calls))
print("attempt", calls, flush=True)
sys.exit(1 if calls <= json.loads(script.read_text())["failures"] else 0)
'''
PAUSE = {"name": "pause", "wait": 0}


@pytest.fixture(autouse=True)
def flaky_runner(tmp_path_factory, monkeypatch):
    """Register ``flaky-runner`` and put its package on the import path."""
    package = tmp_path_factory.mktemp("packages") / "flaky_runner"
    package.mkdir()
    (package / "__init__.py").write_text("", encoding="utf-8")
    (package / "__main__.py").write_text(FLAKY_RUNNER, encoding="utf-8")
    monkeypatch.setenv("PYTHONPATH", str(package.parent))
    monkeypatch.syspath_prepend(package.parent)
    monkeypatch.setattr(registry, "RUNNERS", {
        **registry.RUNNERS, "flaky-runner": ModuleRunner("flaky-runner", "flaky_runner")})


def _step(failures: int, **fields) -> dict:
    Path("case.json").write_text(json.dumps({"failures": failures}), encoding="utf-8")
    return {"name": "case", "run": "case.json", "with": "flaky-runner", "isolated": True, **fields}


def _workflow(*steps: dict, **settings) -> str:
    return json.dumps({**settings, "jobs": {"steps": list(steps)}})


def _run(*steps: dict, **settings):
    return execute_yaml(_workflow(*steps, **settings), "String", RunOptions(run_id="r1"))


def _calls() -> int:
    return int(Path("case.count").read_text(encoding="utf-8"))


class TestAttempts:
    def test_a_step_that_passes_later_passes_and_is_flaky(self):
        result = _run(_step(1, retry=3))

        assert result.status.value == "passed"
        assert (result.steps[0].attempts, result.steps[0].flaky) == (2, True)
        assert _calls() == 2

    def test_the_step_says_why_it_failed_before(self):
        result = _run(_step(1, retry=1))

        assert result.steps[0].message.startswith("passed on attempt 2; before: ")
        assert "exit" in result.steps[0].message

    def test_a_step_that_keeps_failing_fails_after_its_last_attempt(self):
        result = _run(_step(9, retry=2))

        assert (result.steps[0].status.value, result.steps[0].attempts) == ("failed", 3)
        assert result.steps[0].flaky is False
        assert _calls() == 3

    def test_a_step_that_passes_at_once_runs_once(self):
        result = _run(_step(0, retry=5))

        assert (result.steps[0].attempts, result.steps[0].flaky, result.steps[0].message) == (1, False, None)

    def test_without_retry_a_step_runs_once(self):
        assert _run(_step(1)).steps[0].attempts == 1

    def test_a_step_that_cannot_start_is_tried_again_and_stops_the_run(self):
        broken = {"name": "broken", "run": "absent.json", "with": "file-runner", "retry": 1}

        result = _run(broken, PAUSE)

        assert [(step.name, step.status.value, step.attempts) for step in result.steps] == [
            ("broken", "error", 2), ("pause", "cancelled", 1)]

    def test_no_attempt_starts_once_the_workflow_has_used_up_its_time(self):
        never = {"name": "never", "wait_for": {"file": "absent"}, "timeout": 30, "retry": 50}

        result = _run(never, timeout=1)

        assert result.steps[0].attempts == 1
        assert result.status.value == "error"


class TestResult:
    def test_only_the_last_attempt_is_counted(self):
        result = _run(_step(2, retry=2))

        assert [runner.retried for runner in result.runners] == [True, True, False]
        assert result.summary()["total"] == 1
        assert result.summary()["failed"] == 0

    def test_the_failed_attempts_of_a_flaky_step_keep_their_artifacts(self):
        result = _run(_step(1, retry=1))

        first, last = result.runners
        assert "attempt 1" in Path(result.artifact_dir, first.artifact_dir, "stdout.log").read_text(encoding="utf-8")
        assert last.artifact_dir is None

    def test_the_reports_mark_the_step_and_count_it_as_passed(self):
        _run(_step(1, retry=1), report_formats=["json", "html", "junit", "markdown"])

        report = Path("report")
        saved = json.loads((report / "testpioneer-report.json").read_text(encoding="utf-8"))
        assert (saved["steps"][0]["attempts"], saved["steps"][0]["flaky"]) == (2, True)
        assert "tried again, not counted" in (report / "testpioneer-report.html").read_text(encoding="utf-8")
        assert "passed (flaky)" in (report / "testpioneer-summary.md").read_text(encoding="utf-8")
        junit = ElementTree.parse(next(report.glob("*.xml"))).getroot()  # nosec B314  # written by the run above
        assert (junit.get("tests"), junit.get("failures")) == ("1", "0")

    def test_the_command_line_names_the_flaky_step(self, capsys):
        Path("flow.yml").write_text(_workflow(_step(1, retry=1)), encoding="utf-8")

        assert main(["run", "flow.yml", "--report_formats", "none"]) == 0
        assert "1 flaky step(s): case" in capsys.readouterr().out


@pytest.mark.parametrize("value", [-1, 1.5, True, "2"])
def test_a_value_that_is_no_count_is_refused_before_anything_runs(value):
    step = _step(0, retry=value)

    with pytest.raises(YamlException, match="retry of step 'case' must be a whole number"):
        _run(step)
    assert not Path("case.count").exists()
