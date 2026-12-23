"""Render a run result as one self-contained HTML page.

The page has no script and loads nothing. Every value that comes from a workflow or a runner is
escaped, and the only links are relative paths to the run's own artifact files and places on the
page. It answers in this order: did the run pass, where in the run did it break, what failed and
why, and only then every step and runner in full.
"""
from __future__ import annotations

import html
import os
from collections import Counter
from collections.abc import Iterable, Sequence
from pathlib import Path
from urllib.parse import quote

from test_pioneer.models.result import CaseResult, RunnerResult, RunResult, Status, StepResult
from test_pioneer.report.html_style import STYLE

# Failures of one runner that are listed at the top; its own section has all of them.
_TOP_FAILURES = 10
# The narrowest part of the time strip, as a share of the run: a step of no length can still be seen.
_NARROWEST = 0.004
_POLICY = "default-src 'none'; style-src 'unsafe-inline'"


def _esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def _badge(status: Status) -> str:
    return f'<span class="badge {status.value}">{status.value}</span>'


def _remark(text: str, css_class: str) -> str:
    return f'<span class="{css_class}">{text}</span>'


def _duration(milliseconds: int) -> str:
    if milliseconds >= 60_000:
        return f"{milliseconds // 60_000} min {milliseconds % 60_000 // 1000} s"
    return f"{milliseconds / 1000:.1f} s" if milliseconds >= 1000 else f"{milliseconds} ms"


def _moment(timestamp: str) -> str:
    """Return a UTC timestamp as people write it; the exact one stays in the markup."""
    shown = timestamp[:19].replace("T", " ") + " UTC" if timestamp.endswith("Z") else timestamp
    return f'<time datetime="{_esc(timestamp)}">{_esc(shown)}</time>'


def _count(number: int, singular: str) -> str:
    return f"{number} {singular}" if number == 1 else f"{number} {singular}s"


def _hidden_by_filter(status: Status, flaky: bool = False) -> str:
    """Return the class of what "only what did not pass" hides."""
    return " is-passed" if status is Status.PASSED and not flaky else ""


def _verdict(result: RunResult) -> str:
    """Say in a sentence or two how the run went."""
    steps = Counter(step.status for step in result.steps)
    total, broken = len(result.steps), steps[Status.FAILED] + steps[Status.ERROR]
    if not total:
        return "No step ran."
    if broken:
        sentence = f"{broken} of {_count(total, 'step')} did not pass."
    elif steps[Status.CANCELLED]:
        sentence = f"{steps[Status.PASSED]} of {_count(total, 'step')} passed."
    else:
        sentence = "The only step passed." if total == 1 else f"All {total} steps passed."
    if steps[Status.CANCELLED]:
        sentence += f" {_count(steps[Status.CANCELLED], 'step')} did not run."
    if result.flaky_steps():
        sentence += f" {_count(len(result.flaky_steps()), 'step')} passed only on a later attempt."
    cases = result.case_summary()
    if cases["total"]:
        failed = cases["total"] - cases["passed"]
        sentence += f" {_count(cases['total'], 'test')} recorded, {failed or 'none'} failed."
    return sentence


def _strip(steps: Sequence[StepResult], total_ms: int) -> str:
    """Draw the steps one after the other, each as wide as it took long."""
    if not steps:
        return ""
    narrowest = max(1, int(sum(step.duration_ms for step in steps) * _NARROWEST))
    parts = []
    for index, step in enumerate(steps, start=1):
        label = _esc(f"{step.name}: {step.status.value}, {_duration(step.duration_ms)}")
        parts.append(
            f'<li class="{step.status.value}" style="flex-grow:{max(step.duration_ms, narrowest)}">'
            f'<a href="#step-{index}" title="{label}" aria-label="{label}"><span>{_esc(step.name)}</span>'
            f"<span>{_duration(step.duration_ms)}</span></a></li>")
    return (f'<nav class="strip" aria-label="Steps by time"><ol>{"".join(parts)}</ol>'
            f'<div class="axis"><span>0 s</span><span>{_duration(total_ms)}</span></div></nav>')


def _grouped(cases: Iterable[CaseResult]) -> list[tuple[CaseResult, int]]:
    """Count equal tests: a load test records the same request hundreds of times."""
    return list(Counter(cases).items())


def _case_table(cases: Iterable[CaseResult]) -> str:
    """List tests; how often each was recorded is a column of its own when one was more than once."""
    groups = _grouped(cases)
    repeated = any(number > 1 for _, number in groups)
    rows = "".join(
        f"<tr><td>{_badge(case.status)}</td><td class=\"test\">{_esc(case.name)}</td>"
        + (f'<td class="num">{number}</td>' if repeated else "")
        + f"<td class=\"msg\">{_esc(case.message or '')}</td></tr>" for case, number in groups)
    times = '<th class="num">Times</th>' if repeated else ""
    return ('<div class="scroll"><table class="cases"><thead><tr><th>Result</th><th>Test</th>'
            f"{times}<th>Message</th></tr></thead><tbody>{rows}</tbody></table></div>")


def _case_sections(cases: Sequence[CaseResult]) -> str:
    """Tests of one runner: failures in full, what passed folded away."""
    failed = [case for case in cases if case.status is not Status.PASSED]
    passed = [case for case in cases if case.status is Status.PASSED]
    text = _case_table(failed) if failed else ""
    if passed:
        text += (f"<details><summary>{_count(len(passed), 'test')} passed</summary>"
                 f"{_case_table(passed)}</details>")
    return text


class _Page:  # pylint: disable=too-few-public-methods  # one entry point over shared state
    """Builds the page for one result; links are made relative to where the page is written."""

    def __init__(self, result: RunResult, directory: Path) -> None:
        self._result = result
        self._directory = directory

    def render(self) -> str:
        """Return the whole HTML document."""
        result = self._result
        name = _esc(result.workflow or "inline YAML")
        body = [self._head(name), "<main>", *self._failures(), self._steps(), *self._runners(), "</main>"]
        return ("<!DOCTYPE html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n"
                "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n"
                f"<meta http-equiv=\"Content-Security-Policy\" content=\"{_POLICY}\">\n"
                f"<title>{result.status.value.capitalize()}: {name}, run {_esc(result.run_id)}</title>\n"
                f"<style>{STYLE}</style>\n</head>\n<body>\n" + "\n".join(filter(None, body)) + "\n</body>\n</html>\n")

    def _head(self, name: str) -> str:
        result = self._result
        facts = (("Workflow", name), ("Run", _esc(result.run_id)), ("Started", _moment(result.started_at)),
                 ("Duration", _duration(result.duration_ms)))
        notes = [f'<p class="note msg">{_esc(result.message)}</p>'] if result.message else []
        notes += [f'<p class="note">Warning: {_esc(warning)}</p>' for warning in result.warnings]
        return (f'<header class="top {result.status.value}"><div><h1>{result.status.value.capitalize()}</h1>'
                f'<p class="verdict">{_verdict(result)}</p><dl class="facts">'
                + "".join(f"<div><dt>{term}</dt><dd>{value}</dd></div>" for term, value in facts)
                + f"</dl>{''.join(notes)}{_strip(result.steps, result.duration_ms)}</div></header>")

    def _failures(self) -> list[str]:
        """What did not pass, with its reason and the files that show more."""
        parts: list[str] = []
        explained: set[str] = set()
        for number, runner in enumerate(self._result.runners, start=1):
            if runner.retried or runner.status in (Status.PASSED, Status.CANCELLED):
                continue
            explained.add(runner.step)
            parts.append(self._failed_runner(number, runner))
        for index, step in enumerate(self._result.steps, start=1):
            if step.status in (Status.FAILED, Status.ERROR) and step.name not in explained:
                parts.append(self._failure(step.status, step.name, f'<a href="#step-{index}">Step {index}</a>, '
                                           f"{_esc(step.action)}", step.message))
        return ["<h2>What failed</h2>", *parts] if parts else []

    @staticmethod
    def _failure(status: Status, title: str, where: str, message: str | None, files: str = "") -> str:
        text = f'<p class="msg">{_esc(message)}</p>' if message else ""
        return (f'<section class="failure {status.value}"><h3>{_esc(title)}</h3>'
                f'<p class="muted">{where}</p>{text}{files}</section>')

    def _failed_runner(self, number: int, runner: RunnerResult) -> str:
        where = (f'<a href="#runner-{number}">{_esc(runner.runner)}: {_esc(runner.script)}</a> '
                 f"in step {_esc(runner.step)}")
        failed = [case for case in runner.cases if case.status is not Status.PASSED]
        if not failed:
            return self._failure(runner.status, runner.script, where, runner.message, self._files(runner))
        groups = _grouped(failed)
        parts = [self._failure(case.status, case.name, where + (f", {times} times" if times > 1 else ""), case.message)
                 for case, times in groups[:_TOP_FAILURES]]
        if len(groups) > _TOP_FAILURES:
            parts.append(f'<p><a href="#runner-{number}">{len(groups) - _TOP_FAILURES} more of this runner</a></p>')
        return "".join(parts)

    def _filter(self) -> str:
        """A switch that hides what passed, when there is something else to see."""
        passed = [step.status is Status.PASSED and not step.flaky for step in self._result.steps]
        if all(passed) or not any(passed):
            return ""
        return '<label class="only"><input type="checkbox" id="only"> Show only what did not pass</label>'

    def _steps(self) -> str:
        rows = "".join(
            f'<tr id="step-{index}" class="{_hidden_by_filter(step.status, step.flaky).strip()}">'
            f"<td class=\"num\">{index}</td><td>{_esc(step.name)}</td><td>{_esc(step.action)}</td>"
            f"<td>{_badge(step.status)}{' ' + _remark('flaky', 'flaky') if step.flaky else ''}</td>"
            f"<td class=\"num\">{_duration(step.duration_ms)}</td>"
            f"<td class=\"msg\">{_esc(step.message or '')}</td></tr>"
            for index, step in enumerate(self._result.steps, start=1))
        return (f'<div class="bar"><h2>Steps</h2>{self._filter()}</div><div class="scroll"><table class="steps">'
                '<thead><tr><th class="num">#</th><th>Step</th><th>Action</th><th>Result</th>'
                '<th class="num">Duration</th><th>Message</th></tr></thead>'
                f"<tbody>{rows}</tbody></table></div>") if rows else ""

    def _href(self, relative: str) -> str | None:
        """Link to a file of the run's artifact directory, relative to the page."""
        if self._result.artifact_dir is None:
            return None
        target = Path(self._result.artifact_dir) / relative
        try:
            path = os.path.relpath(target, self._directory)
        except ValueError:
            # Another drive on Windows: there is no relative path.
            return target.resolve().as_uri()
        return quote(Path(path).as_posix())

    def _files(self, runner: RunnerResult) -> str:
        items = []
        for artifact in runner.artifacts:
            href = self._href(artifact.path)
            name = _esc(artifact.path.rsplit("/", 1)[-1])
            label = f'<a href="{_esc(href)}">{name}</a>' if href else name
            mark = " (runner report)" if artifact.path == runner.report else ""
            detail = f"{_esc(artifact.kind)}, {artifact.size} bytes{mark}"
            items.append(f'<li>{label} <span class="muted">{detail}</span></li>')
        return '<ul class="files">' + "".join(items) + "</ul>" if items else ""

    def _runners(self) -> list[str]:
        return ["<h2>Runners</h2>", *(self._runner(number, runner)
                                      for number, runner in enumerate(self._result.runners, start=1))] \
            if self._result.runners else []

    def _runner(self, number: int, runner: RunnerResult) -> str:
        opened = " open" if runner.status is not Status.PASSED and not runner.retried else ""
        facts = [f"Step {_esc(runner.step)}"]
        if runner.exit_code is not None:
            facts.append(f"exit code {runner.exit_code}")
        message = f'<p class="msg">{_esc(runner.message)}</p>' if runner.message else ""
        return (f'<details id="runner-{number}" class="runner{_hidden_by_filter(runner.status)}"{opened}>'
                f"<summary><h3>{_esc(runner.runner)}: {_esc(runner.script)}</h3>"
                f"{_remark('tried again, not counted', 'muted') if runner.retried else ''}"
                f"{_badge(runner.status)}"
                f'<span class="num">{_duration(runner.duration_ms)}</span></summary>'
                f'<div class="inside"><p class="muted">{", ".join(facts)}</p>{message}'
                f"{_case_sections(runner.cases)}{self._files(runner)}</div></details>")


def render_html(result: RunResult, directory: Path) -> str:
    """Return the HTML report of a run, with artifact links relative to ``directory``."""
    return _Page(result, directory).render()
