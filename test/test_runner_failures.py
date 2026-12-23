"""Tests for test_pioneer.runner.failures: failed actions of a runner called in this process.

The contract tests use the installed runner packages. A release that moves its counter would
otherwise only add a log line, and failed scripts would pass again.
"""
import json
import sys
from importlib import import_module
from types import SimpleNamespace

import pytest

from test_pioneer import execute_yaml
from test_pioneer.runner.failures import count_failures

GUI_EXECUTOR = "je_auto_control.utils.executor.action_executor"

INSTALLED = [
    ("web-runner", "je_web_runner"),
    ("api-runner", "je_api_testka"),
    ("load-runner", "je_load_density"),
    ("file-runner", "automation_file"),
]


def _workflow(action: str, target: str) -> str:
    return f"""
jobs:
  steps:
    - name: script
      {action}: {target}
      with: file-runner
    - name: after
      wait: 0
"""


def _write_script(path, *actions) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(actions), encoding="utf-8")


class TestInstalledRunners:
    @pytest.mark.parametrize("runner, package", INSTALLED)
    def test_an_unknown_action_is_counted(self, runner, package):
        execute_action = import_module(package).execute_action

        with count_failures(runner) as failures:
            execute_action([["no_such_action"], ["no_such_action_either"]])

        assert failures() == 2

    @pytest.mark.parametrize("runner, package", INSTALLED)
    def test_the_failures_of_an_earlier_call_do_not_count(self, runner, package):
        import_module(package).execute_action([["no_such_action"]])

        with count_failures(runner) as failures:
            pass

        assert failures() == 0

    @pytest.mark.parametrize("package", ["je_web_runner", "je_api_testka", "je_load_density"])
    def test_the_executor_gets_its_own_settings_back(self, package):
        executor = import_module(package).executor
        runner = next(name for name, known in INSTALLED if known == package)
        before = executor.settings

        with count_failures(runner):
            assert executor.settings is not before

        assert executor.settings is before

    def test_a_failed_request_adds_to_the_count(self):
        import je_api_testka
        records = je_api_testka.test_record_instance.error_record_list

        with count_failures("api-runner") as failures:
            records.append([{}, "refused"])
            counted = failures()
        records.pop()

        assert counted == 1


class TestOtherRunners:
    def test_the_gui_runner_counts_from_what_it_recorded_before(self, monkeypatch):
        recorded = iter([3, 5])
        module = SimpleNamespace(recorded_failures=lambda: next(recorded))
        monkeypatch.setattr("test_pioneer.runner.failures.import_module", {GUI_EXECUTOR: module}.__getitem__)

        with count_failures("gui-runner") as failures:
            counted = failures()

        assert counted == 2

    def test_a_runner_without_a_counter_counts_nothing(self):
        with count_failures("some-plugin") as failures:
            counted = failures()

        assert counted == 0

    def test_a_counter_that_moved_is_logged_and_does_not_stop_the_script(self, monkeypatch, caplog):
        monkeypatch.setitem(sys.modules, "automation_file", SimpleNamespace(executor=object()))

        with count_failures("file-runner") as failures:
            counted = failures()

        assert counted == 0
        assert "Failed actions of file-runner are not counted" in caplog.text


class TestWorkflow:
    def test_a_failed_action_fails_the_run_and_the_next_step_runs(self, tmp_path):
        _write_script(tmp_path / "bad.json", ["no_such_action"])

        result = execute_yaml(_workflow("run", "bad.json"), yaml_type="String")

        assert result.status.value == "failed"
        assert result.runners[0].message == "1 action(s) failed"
        assert [step.status.value for step in result.steps] == ["failed", "passed"]

    def test_every_script_of_a_folder_counts(self, tmp_path):
        _write_script(tmp_path / "scripts" / "a.json", ["no_such_action"])
        _write_script(tmp_path / "scripts" / "b.json", ["no_such_action"])

        result = execute_yaml(_workflow("run_folder", "scripts"), yaml_type="String")

        assert result.runners[0].message == "2 action(s) failed"

    def test_a_script_without_a_failure_passes(self, tmp_path):
        _write_script(tmp_path / "good.json", ["FA_create_dir", {"dir_path": str(tmp_path / "made")}])

        result = execute_yaml(_workflow("run", "good.json"), yaml_type="String")

        assert result.status.value == "passed"
