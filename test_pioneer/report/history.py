"""Compare the newest run of a workflow with the runs before it, from their JSON reports.

A manifest holds the same data as a JSON report, so both can be read. Reports are grouped by
workflow and put in order by the time their runs started, whatever order they are given in.
"""
from __future__ import annotations

import json
import statistics
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from test_pioneer.models.result import RESULT_FORMAT_VERSION, Status, worst_status
from test_pioneer.report.markdown_report import plain_text
from test_pioneer.utils.exception.exceptions import WrongInputException

# A step is slower when it took this much longer than it usually does, in proportion and in time.
SLOWER_FACTOR = 1.5
SLOWER_MS = 1000
# Passed, failed and passed again, or the other way round.
_FLAKY_CHANGES = 2
_FAILURES = (Status.FAILED, Status.ERROR)
_RUNNER_ACTIONS = ("run", "run_folder", "parallel_run")


@dataclass(frozen=True)
class Finding:
    """A test or a step, and what there is to say about it."""

    name: str
    detail: str = ""

    def to_dict(self) -> dict[str, object]:
        """Return the JSON form."""
        return {"name": self.name, "detail": self.detail}


@dataclass
class Comparison:
    """What changed in the newest run of a workflow. ``earlier`` is the number of runs before it."""

    workflow: str
    run_id: str
    earlier: int
    new_failures: list[Finding] = field(default_factory=list)
    still_failing: list[Finding] = field(default_factory=list)
    fixed: list[Finding] = field(default_factory=list)
    flaky: list[Finding] = field(default_factory=list)
    slower: list[Finding] = field(default_factory=list)

    def sections(self) -> list[tuple[str, list[Finding]]]:
        """Return the findings by title, in the order they are shown."""
        return [("New failures", self.new_failures), ("Still failing", self.still_failing), ("Fixed", self.fixed),
                ("Flaky", self.flaky), ("Slower steps", self.slower)]

    def to_dict(self) -> dict[str, object]:
        """Return the JSON form."""
        return {
            "workflow": self.workflow, "run_id": self.run_id, "earlier": self.earlier,
            **{title.lower().replace(" ", "_"): [finding.to_dict() for finding in findings]
               for title, findings in self.sections()},
        }


@dataclass(frozen=True)
class _Outcome:
    status: Status
    message: str = ""


@dataclass(frozen=True)
class _Run:
    """One report, reduced to what is compared. Durations are those of the steps that simply passed."""

    workflow: str
    run_id: str
    started_at: str
    outcomes: Mapping[str, _Outcome]
    durations: Mapping[str, int]
    flaky: Mapping[str, str]


def _mappings(value: object) -> list[Mapping[str, object]]:
    if not isinstance(value, list) or not all(isinstance(item, dict) for item in value):
        raise ValueError("a list of objects is missing")
    return value


def _outcomes(report: Mapping[str, object]) -> dict[str, _Outcome]:
    """Return the outcome of every test: a recorded one, else the script, else the step itself.

    What was cancelled did not run and is left out. Of several tests with one name the worst counts.
    """
    found: list[tuple[str, Mapping[str, object]]] = [
        (str(step["name"]), step) for step in _mappings(report.get("steps")) if step["action"] not in _RUNNER_ACTIONS]
    for runner in _mappings(report.get("runners")):
        if runner.get("retried"):
            continue
        name = f"{runner['step']} > {runner['script']}"
        cases = _mappings(runner.get("cases"))
        found += [(f"{name} > {case['name']}", case) for case in cases] or [(name, runner)]
    outcomes: dict[str, _Outcome] = {}
    for name, item in found:
        outcome = _Outcome(Status(str(item["status"])), str(item.get("message") or ""))
        before = outcomes.get(name)
        if outcome.status is Status.CANCELLED:
            continue
        if before is None or worst_status([before.status, outcome.status]) is not before.status:
            outcomes[name] = outcome
    return outcomes


def _parse(report: object) -> _Run:
    if not isinstance(report, dict) or "format_version" not in report:
        raise ValueError("it is not a TestPioneer report")
    version = str(report["format_version"])
    if version.partition(".")[0] != RESULT_FORMAT_VERSION.partition(".")[0]:
        raise ValueError(f"format version {version} is not supported")
    steps = _mappings(report.get("steps"))
    flaky = {str(step["name"]): str(step.get("message") or "") for step in steps if step.get("flaky")}
    durations = {str(step["name"]): int(str(step["duration_ms"])) for step in steps
                 if step["status"] == Status.PASSED and not step.get("flaky")}
    return _Run(str(report.get("workflow") or "inline YAML").replace("\\", "/"), str(report["run_id"]),
                str(report["started_at"]), _outcomes(report), durations, flaky)


def _load(path: str) -> _Run:
    try:
        return _parse(json.loads(Path(path).read_text(encoding="utf-8")))
    except KeyError as error:
        raise WrongInputException(f"{path}: the report has no {error}") from error
    except (OSError, ValueError, RecursionError) as error:
        raise WrongInputException(f"{path}: {error}") from error


def _flaky(name: str, runs: Sequence[_Run]) -> Finding | None:
    """Say how often a test failed when its outcome keeps changing without it staying that way."""
    failed = [run.outcomes[name].status in _FAILURES for run in runs if name in run.outcomes]
    changes = sum(1 for before, after in zip(failed, failed[1:], strict=False) if before != after)
    return Finding(name, f"failed in {sum(failed)} of {len(failed)} runs") if changes >= _FLAKY_CHANGES else None


def _slower(newest: _Run, earlier: Sequence[_Run]) -> Iterable[Finding]:
    for name, duration in newest.durations.items():
        before = [run.durations[name] for run in earlier if name in run.durations]
        usual = statistics.median(before) if before else duration
        if duration > usual * SLOWER_FACTOR and duration - usual > SLOWER_MS:
            yield Finding(name, f"{duration / 1000:.1f} s, usually {usual / 1000:.1f} s")


def _compare(runs: Sequence[_Run]) -> Comparison:
    *earlier, newest = runs
    result = Comparison(newest.workflow, newest.run_id, len(earlier))
    for name, outcome in newest.outcomes.items():
        last = next((run.outcomes[name] for run in reversed(earlier) if name in run.outcomes), None)
        failed_before = last is not None and last.status in _FAILURES
        if outcome.status in _FAILURES:
            (result.still_failing if failed_before else result.new_failures).append(Finding(name, outcome.message))
        elif failed_before:
            result.fixed.append(Finding(name))
        flaky = _flaky(name, runs)
        if flaky is not None:
            result.flaky.append(flaky)
    result.flaky += [Finding(name, message) for name, message in newest.flaky.items()]
    result.slower += _slower(newest, earlier)
    return result


def compare_reports(paths: Sequence[str]) -> list[Comparison]:
    """Compare the newest run of each workflow with the runs before it.

    ``paths`` are JSON reports or manifests. A failure is new when the test did not fail the last
    time it ran. Raises ``WrongInputException`` for a file that is not a report.
    """
    # A report and the manifest of the same run count once.
    runs = {(run.workflow, run.run_id): run for run in map(_load, paths)}
    by_workflow: dict[str, list[_Run]] = {}
    for run in sorted(runs.values(), key=lambda item: item.started_at):
        by_workflow.setdefault(run.workflow, []).append(run)
    return [_compare(group) for group in by_workflow.values()]


def _one_line(text: str) -> str:
    """Return a text of a report without what a terminal would act on."""
    return " ".join("".join(char if char.isprintable() else " " for char in text).split())


def render_text(comparison: Comparison) -> str:
    """Return a comparison for a terminal."""
    lines = [f"{_one_line(comparison.workflow)}: run {_one_line(comparison.run_id)}, "
             f"compared with {comparison.earlier} earlier run(s)"]
    for title, findings in comparison.sections():
        if findings:
            lines.append(f"  {title} ({len(findings)})")
        for finding in findings:
            detail = f": {_one_line(finding.detail)}" if finding.detail else ""
            lines.append(f"    {_one_line(finding.name)}{detail}")
    return "\n".join(lines if len(lines) > 1 else [*lines, "  Nothing changed"]) + "\n"


def render_markdown_comparison(comparison: Comparison) -> str:
    """Return a comparison for a CI job page."""
    lines = [f"## {plain_text(comparison.workflow)}", "",
             f"Run {plain_text(comparison.run_id)}, compared with {comparison.earlier} earlier run(s).", ""]
    for title, findings in comparison.sections():
        if findings:
            lines += [f"### {title} ({len(findings)})", ""]
            lines += [f"- {plain_text(finding.name)}" + (f": {plain_text(finding.detail)}" if finding.detail else "")
                      for finding in findings]
            lines.append("")
    return "\n".join(lines if len(lines) > 4 else [*lines, "Nothing changed.", ""])
