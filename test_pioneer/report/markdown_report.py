"""Render a run result as a short Markdown summary, for a CI job page or a pull request comment.

It shows the steps and what did not pass; the HTML report has the rest.
"""
from __future__ import annotations

import html
import re

from test_pioneer.models.result import RunnerResult, RunResult, Status

# A job page shows a limited amount of text, and nobody reads the hundredth failure there.
_MAX_FAILURES = 50
_MAX_TEXT = 300
_SPECIAL = re.compile(r"([\\`*_{}\[\]|~#])")


def plain_text(value: object) -> str:
    """Return a value on one line, shortened, with nothing left that Markdown or HTML would read."""
    text = " ".join(str(value).split())
    if len(text) > _MAX_TEXT:
        text = text[:_MAX_TEXT] + "..."
    return _SPECIAL.sub(r"\\\1", html.escape(text, quote=False))


def _seconds(milliseconds: int) -> str:
    return f"{milliseconds / 1000:.1f} s"


def _row(*cells: object) -> str:
    return "| " + " | ".join(plain_text(cell) for cell in cells) + " |"


def _table(*names: str) -> list[str]:
    return [_row(*names), "|" + " --- |" * len(names)]


def _counts(counts: dict[str, int], label: str) -> str:
    parts = [f"{counts[status.value]} {status.value}" for status in Status if counts[status.value]]
    return f"{counts['total']} {label}" + (f" ({', '.join(parts)})" if parts else "")


def _failures(runner: RunnerResult) -> list[str]:
    """Return a row for each failed test of a runner, or one for the runner when it recorded none."""
    failed = [case for case in runner.cases if case.status is not Status.PASSED]
    if failed:
        return [_row(runner.runner, runner.script, case.name, case.status.value, case.message or "")
                for case in failed]
    if runner.status is Status.PASSED:
        return []
    return [_row(runner.runner, runner.script, "", runner.status.value, runner.message or "")]


def render_markdown(result: RunResult) -> str:
    """Return the Markdown summary of a run."""
    lines = [
        f"## TestPioneer: {result.status.value}", "",
        f"Run {plain_text(result.run_id)} of {plain_text(result.workflow or 'inline YAML')}, "
        f"{_seconds(result.duration_ms)}: "
        f"{_counts(result.summary(), 'runner execution(s)')}, {_counts(result.case_summary(), 'recorded test(s)')}.",
        "",
    ]
    if result.message:
        lines += [f"**{plain_text(result.message)}**", ""]
    lines += _table("Step", "Action", "Status", "Duration", "Message")
    lines += [_row(step.name, step.action, f"{step.status.value} (flaky)" if step.flaky else step.status.value,
                   _seconds(step.duration_ms), step.message or "") for step in result.steps]
    failures = [row for runner in result.final_runners() for row in _failures(runner)]
    if failures:
        lines += ["", "### Not passed", "", *_table("Runner", "Script", "Test", "Status", "Message"),
                  *failures[:_MAX_FAILURES]]
        if len(failures) > _MAX_FAILURES:
            lines += ["", f"{len(failures) - _MAX_FAILURES} more are in the HTML report."]
    if result.warnings:
        lines += ["", "### Warnings", "", *(f"- {plain_text(warning)}" for warning in result.warnings)]
    return "\n".join(lines) + "\n"
