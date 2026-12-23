"""Tests for the Markdown summary of a run."""
from pathlib import Path

from test_pioneer import RunOptions, execute_yaml
from test_pioneer.models.result import CaseResult, RunnerResult, RunResult, Status, StepResult
from test_pioneer.report.markdown_report import render_markdown


def _result(cases: list) -> RunResult:
    runner = RunnerResult("api-runner", "tests/a.json", "api", Status.FAILED, message="1 failed", cases=cases)
    return RunResult("r1", Status.FAILED, workflow="tests/test.yaml", duration_ms=1500, runners=[runner],
                     steps=[StepResult("api", "run", Status.FAILED, duration_ms=1200)], warnings=["a | b"])


def test_steps_failures_and_warnings_are_shown():
    cases = [CaseResult("GET /ok", Status.PASSED), CaseResult("GET /bad", Status.FAILED, "404")]
    text = render_markdown(_result(cases))
    assert text.startswith("## TestPioneer: failed\n\nRun r1 of tests/test.yaml, 1.5 s: "
                           "1 runner execution(s) (1 failed), 2 recorded test(s) (1 passed, 1 failed).\n")
    assert "| api | run | failed | 1.2 s |  |" in text
    assert "| api-runner | tests/a.json | GET /bad | failed | 404 |" in text
    assert "GET /ok" not in text
    assert r"- a \| b" in text


def test_a_runner_without_recorded_tests_has_a_row_of_its_own():
    assert "| api-runner | tests/a.json |  | failed | 1 failed |" in render_markdown(_result([]))


def test_what_a_runner_wrote_cannot_change_the_page():
    name = "<img src=x> | [link](http://x) `code`\n## heading " + "x" * 400
    text = render_markdown(_result([CaseResult(name, Status.FAILED)]))
    (row,) = [line for line in text.splitlines() if "img" in line]
    assert r"&lt;img src=x&gt; \| \[link\](http://x) \`code\` \#\# heading" in row
    assert row.endswith("... | failed |  |")


def test_only_the_first_failures_are_listed():
    text = render_markdown(_result([CaseResult(f"case {number}", Status.FAILED) for number in range(53)]))
    assert text.count("| failed |") == 51
    assert "3 more are in the HTML report." in text


def test_a_run_writes_it_when_asked():
    result = execute_yaml("report_formats: [markdown]\njobs:\n  steps:\n    - name: a\n      wait: 0\n", "String",
                          RunOptions(run_id="r1"))
    assert [Path(path) for path in result.reports] == [Path("report/testpioneer-summary.md")]
    assert "## TestPioneer: passed" in Path("report/testpioneer-summary.md").read_text(encoding="utf-8")
