"""``compare``: what changed in the newest run of a workflow."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from test_pioneer import RunOptions, compare_reports, execute_yaml
from test_pioneer.cli import main
from test_pioneer.models.result import CaseResult, RunnerResult, RunResult, Status, StepResult
from test_pioneer.report.history import Finding
from test_pioneer.utils.exception.exceptions import WrongInputException

PASSED, FAILED, ERROR, CANCELLED = Status.PASSED, Status.FAILED, Status.ERROR, Status.CANCELLED


def _report(number: int, steps=(), runners=(), workflow: str = "flow.yml") -> str:
    """Write the report of run ``number`` and return its path."""
    result = RunResult(f"r{number}", started_at=f"2026-12-23T10:00:0{number}.000Z", workflow=workflow,
                       steps=list(steps), runners=list(runners))
    path = Path(f"{Path(workflow).stem}-{number}.json")
    path.write_text(json.dumps(result.to_dict()), encoding="utf-8")
    return str(path)


def _step(status: Status, name: str = "wait", duration: int = 0, attempts: int = 1, message: str | None = None):
    return StepResult(name, "wait", status, duration_ms=duration, attempts=attempts, message=message)


def _runner(*cases: tuple[str, Status], status: Status = PASSED, retried: bool = False) -> RunnerResult:
    return RunnerResult("api-runner", "a.json", "api", status, retried=retried,
                        cases=[CaseResult(name, outcome, "boom" if outcome is not PASSED else None)
                               for name, outcome in cases])


def _compared(*paths: str):
    (comparison,) = compare_reports(paths)
    return comparison


class TestFailures:
    def test_a_test_that_passed_before_is_a_new_failure(self):
        found = _compared(_report(1, runners=[_runner(("GET /", PASSED))]),
                          _report(2, runners=[_runner(("GET /", FAILED))]))

        assert found.new_failures == [Finding("api > a.json > GET /", "boom")]
        assert (found.run_id, found.earlier) == ("r2", 1)

    def test_a_test_that_was_not_there_before_is_a_new_failure(self):
        assert _compared(_report(1), _report(2, [_step(ERROR)])).new_failures == [Finding("wait")]

    def test_a_test_that_failed_before_too_is_still_failing(self):
        found = _compared(_report(1, [_step(ERROR)]), _report(2, [_step(FAILED)]))

        assert (found.new_failures, found.still_failing) == ([], [Finding("wait")])

    def test_a_test_that_passes_again_is_fixed(self):
        assert _compared(_report(1, [_step(FAILED)]), _report(2, [_step(PASSED)])).fixed == [Finding("wait")]

    def test_a_run_in_which_the_test_did_not_run_is_passed_over(self):
        found = _compared(_report(1, [_step(FAILED)]), _report(2, [_step(CANCELLED)]), _report(3, [_step(FAILED)]))

        assert found.still_failing == [Finding("wait")]

    def test_a_script_without_recorded_tests_counts_itself(self):
        found = _compared(_report(1, runners=[_runner()]), _report(2, runners=[_runner(status=ERROR)]))

        assert found.new_failures == [Finding("api > a.json")]

    def test_of_several_tests_with_one_name_the_worst_counts(self):
        mixed = _runner(("GET /", PASSED), ("GET /", FAILED), ("GET /", PASSED))

        assert len(_compared(_report(1), _report(2, runners=[mixed])).new_failures) == 1

    def test_an_attempt_that_was_tried_again_does_not_count(self):
        runners = [_runner(status=FAILED, retried=True), _runner()]

        assert _compared(_report(1), _report(2, runners=runners)).new_failures == []


class TestFlaky:
    def test_a_test_whose_outcome_keeps_changing(self):
        reports = [_report(number, [_step(status)]) for number, status in enumerate((PASSED, FAILED, PASSED), 1)]

        assert _compared(*reports).flaky == [Finding("wait", "failed in 1 of 3 runs")]

    def test_a_test_that_broke_and_stayed_broken_is_not_flaky(self):
        reports = [_report(number, [_step(status)]) for number, status in enumerate((PASSED, FAILED, FAILED), 1)]

        assert _compared(*reports).flaky == []

    def test_a_step_that_passed_on_a_later_attempt(self):
        found = _compared(_report(1), _report(2, [_step(PASSED, attempts=2, message="passed on attempt 2")]))

        assert found.flaky == [Finding("wait", "passed on attempt 2")]


class TestSlower:
    @pytest.mark.parametrize("durations, detail", [
        ((2000, 2200, 9000, 4000), "4.0 s, usually 2.2 s"),
        ((2000, 2000, 2000, 2900), None),
        ((100, 100, 100, 900), None),
        ((4000,), None),
    ])
    def test_a_step_is_compared_with_the_median_before(self, durations, detail):
        reports = [_report(number, [_step(PASSED, duration=value)]) for number, value in enumerate(durations, 1)]

        assert _compared(*reports).slower == ([Finding("wait", detail)] if detail else [])


class TestReports:
    def test_the_order_of_the_files_does_not_matter(self):
        first, second = _report(1, [_step(PASSED)]), _report(2, [_step(FAILED)])

        assert _compared(second, first) == _compared(first, second)

    def test_one_run_given_twice_counts_once(self):
        first, second = _report(1), _report(2)

        assert _compared(first, second, second).earlier == 1

    def test_each_workflow_is_compared_with_its_own_runs(self):
        paths = [_report(1, workflow="a.yml"), _report(2, workflow="b.yml"), _report(3, workflow="a.yml")]

        assert [(item.workflow, item.run_id, item.earlier) for item in compare_reports(paths)] == [
            ("a.yml", "r3", 1), ("b.yml", "r2", 0)]

    @pytest.mark.parametrize("text, reason", [
        ("[]", "it is not a TestPioneer report"), ("{}", "it is not a TestPioneer report"), ("{", "Expecting"),
        ('{"format_version": "2.0"}', "format version 2.0 is not supported"),
        ('{"format_version": "1.0", "steps": 1}', "a list of objects is missing"),
        ('{"format_version": "1.0", "steps": [{}], "runners": []}', "the report has no"),
    ])
    def test_a_file_that_is_no_report_is_refused(self, text, reason):
        Path("report.json").write_text(text, encoding="utf-8")

        with pytest.raises(WrongInputException, match=f"^report.json: .*{reason}"):
            compare_reports(["report.json"])

    def test_the_reports_of_real_runs_can_be_compared(self):
        Path("flow.yml").write_text(
            "jobs: {steps: [{name: ready, wait_for: {file: ready.txt}, timeout: 1}]}", encoding="utf-8")
        for run_id in ("r1", "r2"):
            execute_yaml("flow.yml", options=RunOptions(run_id=run_id, keep_artifacts="always"))
            Path("ready.txt").write_text("", encoding="utf-8")

        found = _compared(*map(str, Path("artifacts").glob("*/testpioneer/manifest.json")))
        assert (found.run_id, found.fixed) == ("r2", [Finding("ready")])


class TestCommand:
    def test_text(self, capsys):
        paths = [_report(1, [_step(PASSED)]), _report(2, [_step(FAILED, message="late\x1b[2J\nagain")])]

        assert main(["compare", *paths]) == 0
        assert capsys.readouterr().out.splitlines() == [
            "flow.yml: run r2, compared with 1 earlier run(s)", "  New failures (1)", "    wait: late [2J again"]

    def test_nothing_changed(self, capsys):
        assert main(["compare", _report(1), _report(2)]) == 0
        assert capsys.readouterr().out.splitlines()[1] == "  Nothing changed"

    def test_markdown_escapes_what_a_report_holds(self, capsys):
        paths = [_report(1), _report(2, [_step(FAILED, name="<b>*x*")])]

        assert main(["compare", "--format", "markdown", *paths]) == 0
        printed = capsys.readouterr().out
        assert "### New failures (1)" in printed
        assert "- &lt;b&gt;\\*x\\*" in printed

    def test_json(self, capsys):
        assert main(["compare", "--format", "json", _report(1), _report(2, [_step(FAILED)])]) == 0
        (comparison,) = json.loads(capsys.readouterr().out)
        assert comparison["new_failures"] == [{"name": "wait", "detail": ""}]

    @pytest.mark.parametrize("before, status", [(PASSED, 1), (FAILED, 0)])
    def test_a_new_failure_can_fail_the_command(self, before, status):
        paths = [_report(1, [_step(before)]), _report(2, [_step(FAILED)])]

        assert main(["compare", "--fail_on_new", *paths]) == status

    def test_a_pattern_is_expanded_where_the_shell_does_not_do_it(self, capsys):
        _report(1)
        _report(2)

        assert main(["compare", "flow-*.json"]) == 0
        assert "compared with 1 earlier run(s)" in capsys.readouterr().out

    def test_a_file_that_is_no_report_exits_one(self, capsys):
        assert main(["compare", "absent.json"]) == 1
        assert capsys.readouterr().err.startswith("error: absent.json: ")
