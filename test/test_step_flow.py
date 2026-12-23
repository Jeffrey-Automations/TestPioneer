"""Timeouts, ``isolated`` runs, ``continue_on_error`` and ``always_run``, with real sub-processes.

The runner is a stand-in package with the family's ``--execute_file`` command line.
"""
import json
import time
from pathlib import Path

import pytest

from test_pioneer import RunOptions, execute_yaml
from test_pioneer.models.result import Status
from test_pioneer.runner import registry
from test_pioneer.runner.adapter import ModuleRunner
from test_pioneer.utils.exception.exceptions import YamlException

FAKE_RUNNER = '''
import json, sys, time
from pathlib import Path
plan = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
print("ran", Path(sys.argv[2]).name, flush=True)
time.sleep(plan.get("sleep", 0))
sys.exit(plan.get("exit", 0))
'''
OPTIONS = RunOptions(run_id="r1", report_formats=[])
BROKEN = {"name": "broken", "run": "absent.json", "with": "file-runner"}
PAUSE = {"name": "pause", "wait": 0}
# Long enough to start a Python process on a slow machine, far less than the scripts below sleep.
LIMIT = 5


@pytest.fixture(autouse=True)
def fake_runner(tmp_path_factory, monkeypatch):
    """Register ``fake-runner`` and put its package on the import path."""
    package = tmp_path_factory.mktemp("packages") / "fake_runner"
    package.mkdir()
    (package / "__init__.py").write_text("", encoding="utf-8")
    (package / "__main__.py").write_text(FAKE_RUNNER, encoding="utf-8")
    monkeypatch.setenv("PYTHONPATH", str(package.parent))
    monkeypatch.syspath_prepend(str(package.parent))
    monkeypatch.setattr(registry, "RUNNERS", {
        **registry.RUNNERS, "fake-runner": ModuleRunner("fake-runner", "fake_runner")})


def _script(name: str, **plan) -> str:
    Path(name).parent.mkdir(exist_ok=True)
    Path(name).write_text(json.dumps(plan), encoding="utf-8")
    return name


def _run(*steps: dict, **settings):
    return execute_yaml(json.dumps({**settings, "jobs": {"steps": list(steps)}}), "String", OPTIONS)


def _outcome(result) -> list:
    return [(step.name, step.status.value) for step in result.steps]


class TestIsolatedRun:
    def test_the_exit_status_of_the_runner_is_the_result(self):
        step = {"name": "api", "run": _script("case.json", exit=1), "with": "fake-runner", "isolated": True}
        result = _run(step, PAUSE)
        (runner,) = result.runners
        assert (runner.script, runner.status, runner.exit_code) == ("case.json", Status.FAILED, 1)
        # As for any failed test, the steps after it still run.
        assert _outcome(result) == [("api", "failed"), ("pause", "passed")]
        output = Path("artifacts/r1", runner.artifact_dir, "stdout.log").read_text(encoding="utf-8")
        assert output.split() == ["ran", "case.json"]

    def test_each_script_of_a_folder_is_an_execution_of_its_own(self):
        _script("cases/2.json", exit=1)
        _script("cases/1.json")
        result = _run({"name": "all", "run_folder": "cases", "with": "fake-runner", "isolated": True})
        assert [(runner.script, runner.status.value) for runner in result.runners] == [
            ("cases/1.json", "passed"), ("cases/2.json", "failed")]

    @pytest.mark.parametrize(("step", "message"), [
        ({"run": "absent.json", "with": "fake-runner"}, "File does not exist: absent.json"),
        ({"run": 3, "with": "fake-runner"}, "'run' parameter must be a string, got: 3"),
        ({"run": "absent.json", "with": "nope"}, "Invalid runner tag: nope"),
        ({"run_folder": "absent", "with": "fake-runner"}, "Folder does not exist or contains no JSON files: absent"),
    ])
    def test_a_step_that_cannot_start_is_an_error(self, step, message):
        result = _run({"name": "api", "isolated": True, **step}, PAUSE)
        assert _outcome(result) == [("api", "error"), ("pause", "cancelled")]
        assert result.runners[0].message == message

    def test_a_runner_that_is_not_installed_is_an_error(self, monkeypatch):
        monkeypatch.setattr("test_pioneer.executor.run.isolated_run.is_installed", lambda package: False)
        result = _run({"name": "api", "run": _script("a.json"), "with": "fake-runner", "isolated": True})
        assert result.steps[0].message == (
            "'fake-runner' needs the 'fake_runner' package, which is not installed here.")


class TestStepTimeout:
    @pytest.mark.parametrize("action", ["run", "run_folder"])
    def test_a_runner_that_takes_too_long_is_stopped_and_stops_the_run(self, action):
        _script("cases/slow.json", sleep=60)
        path = "cases/slow.json" if action == "run" else "cases"
        started = time.monotonic()
        result = _run({"name": "slow", action: path, "with": "fake-runner", "timeout": 1}, PAUSE)
        assert time.monotonic() - started < 30
        assert _outcome(result) == [("slow", "error"), ("pause", "cancelled")]
        assert result.runners[0].message == "the step timed out after 1 s"

    def test_parallel_run_keeps_what_finished_and_stops_the_rest(self):
        block = {"runners": ["fake-runner", "fake-runner"],
                 "scripts": [_script("quick.json"), _script("slow.json", sleep=60)]}
        result = _run({"name": "both", "parallel_run": block, "timeout": LIMIT}, PAUSE)
        assert [(runner.script, runner.status.value) for runner in result.runners] == [
            ("quick.json", "passed"), ("slow.json", "error")]
        assert _outcome(result) == [("both", "error"), ("pause", "passed")]


class TestWorkflowTimeout:
    def test_it_stops_a_runner_and_cancels_what_follows_except_always_run(self):
        slow = {"name": "slow", "run": _script("slow.json", sleep=60), "with": "fake-runner"}
        result = _run(slow, PAUSE, {**PAUSE, "name": "clean_up", "always_run": True}, timeout=1)
        assert _outcome(result) == [("slow", "error"), ("pause", "cancelled"), ("clean_up", "passed")]
        assert result.runners[0].message == "the workflow timed out after 1 s"

    def test_it_cuts_a_wait_short(self):
        started = time.monotonic()
        result = _run({"name": "long", "wait": 60}, timeout=1)
        assert time.monotonic() - started < 30
        assert (result.status, result.steps[0].message) == (Status.FAILED, "the workflow timed out after 1 s")

    def test_a_step_it_could_not_interrupt_still_ends_the_run(self, monkeypatch):
        def slow_open(url):  # pylint: disable=unused-argument  # called by keyword
            time.sleep(1.1)
            return True

        monkeypatch.setattr("test_pioneer.executor.browser.url.webbrowser.open", slow_open)
        result = _run({"name": "open", "open_url": "https://example.com"}, PAUSE, timeout=1)
        assert _outcome(result) == [("open", "passed"), ("pause", "cancelled")]
        assert (result.status, result.message) == (Status.ERROR, "the workflow timed out after 1 s")


class TestFlow:
    def test_continue_on_error_goes_on_but_the_run_still_fails(self):
        result = _run({**BROKEN, "continue_on_error": True}, PAUSE)
        assert _outcome(result) == [("broken", "error"), ("pause", "passed")]
        assert result.status is Status.ERROR

    def test_always_run_runs_after_a_failure_and_the_steps_around_it_do_not(self):
        cleaning = {"name": "clean_up", "wait": 0, "always_run": True}
        result = _run(BROKEN, PAUSE, cleaning, {**PAUSE, "name": "last"})
        assert _outcome(result) == [
            ("broken", "error"), ("pause", "cancelled"), ("clean_up", "passed"), ("last", "cancelled")]

    def test_an_exception_is_raised_after_the_always_run_steps(self):
        absent = {"name": "server", "open_program": "no-such-program-here"}
        with pytest.raises(FileNotFoundError):
            _run(absent, {**PAUSE, "always_run": True})
        steps = json.loads(Path("artifacts/r1/testpioneer/manifest.json").read_text(encoding="utf-8"))["steps"]
        assert [(step["name"], step["status"]) for step in steps] == [("server", "error"), ("pause", "passed")]

    def test_continue_on_error_covers_an_exception_too(self):
        absent = {"name": "server", "open_program": "no-such-program-here", "continue_on_error": True}
        assert _outcome(_run(absent, PAUSE)) == [("server", "error"), ("pause", "passed")]

    @pytest.mark.parametrize("setting", [
        {"timeout": "5"}, {"timeout": 0}, {"timeout": True}, {"always_run": "yes"}, {"continue_on_error": 1},
    ])
    def test_a_setting_with_a_wrong_value_is_refused_before_anything_runs(self, setting):
        with pytest.raises(YamlException, match=next(iter(setting))):
            _run(PAUSE, {**PAUSE, "name": "second", **setting})

    def test_a_workflow_timeout_with_a_wrong_value_is_refused(self):
        with pytest.raises(YamlException, match="timeout must be a whole number"):
            _run(PAUSE, timeout=-1)


class TestMaxParallel:
    def _block(self, limit: object, *sleeps: float) -> dict:
        scripts = [_script(f"{number}.json", sleep=seconds) for number, seconds in enumerate(sleeps)]
        return {"runners": ["fake-runner"] * len(scripts), "scripts": scripts, "max_parallel": limit}

    def test_no_more_than_the_limit_run_at_once(self):
        result = _run({"name": "all", "parallel_run": self._block(2, 0.4, 0.4, 0.4, 0.4)})
        assert [(runner.script, runner.status.value) for runner in result.runners] == [
            (f"{number}.json", "passed") for number in range(4)]
        for runner in result.runners:
            others = [other for other in result.runners
                      if other.started_at <= runner.started_at < other.finished_at]
            assert len(others) <= 2

    def test_a_script_that_never_started_is_recorded_when_time_is_up(self):
        result = _run({"name": "all", "parallel_run": self._block(1, 60, 0), "timeout": 1})
        assert [runner.message for runner in result.runners] == [
            "the step timed out after 1 s", "not started: the step timed out after 1 s"]

    @pytest.mark.parametrize("limit", [0, "2", True])
    def test_a_limit_that_is_not_a_number_fails_the_step(self, limit):
        result = _run({"name": "all", "parallel_run": self._block(limit, 0)})
        assert result.status is Status.FAILED
        assert "max_parallel" in result.steps[0].message
