"""One workflow run: its ID, its artifact directory and the result being assembled.

``execute_yaml`` opens a session. The step handlers find it with ``current_session`` and report
their runner executions to it; a handler called on its own, outside ``execute_yaml``, finds no
session and behaves as it always did.

Unavailable artifact storage or report writes become warnings. An existing run directory is
rejected before workflow execution so evidence from another run cannot be overwritten or deleted.
"""
from __future__ import annotations

import os
import time
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from contextvars import ContextVar, Token
from dataclasses import dataclass, field
from pathlib import Path
from typing import overload

from test_pioneer.artifacts.capture import tee_output
from test_pioneer.artifacts.collect import as_patterns, collect_files
from test_pioneer.artifacts.context import (
    DEFAULT_ARTIFACTS_PATH,
    ENV_ARTIFACT_DIR,
    ENV_RUN_ID,
    KEEP_ALWAYS,
    KEEP_ON_FAILURE,
    KEEP_POLICIES,
    checked_run_id,
    new_run_id,
    slug,
)
from test_pioneer.artifacts.store import ArtifactStore, RunDirectoryExistsError
from test_pioneer.executor.time.deadline import Deadline, earliest
from test_pioneer.logging.loggin_instance import reset_step_log_sink, set_step_log_sink
from test_pioneer.models.result import RunnerResult, RunResult, Status, StepResult, utc_now, worst_status
from test_pioneer.process.process_manager import process_manager_instance
from test_pioneer.report.formats import DEFAULT_REPORT_FORMATS, DEFAULT_REPORT_PATH, REPORT_FORMATS
from test_pioneer.report.repeats import in_process_records
from test_pioneer.report.service import write_reports
from test_pioneer.runner.failures import count_failures
from test_pioneer.runner.registry import find_runner
from test_pioneer.schema.spec import ACTION_KEYS
from test_pioneer.utils.exception.exceptions import YamlException
from test_pioneer.variables.secrets import MIN_LENGTH, active_mask, add_secret, mask, mask_result

_RUNNER_ACTIONS = ("run", "run_folder")


@dataclass(frozen=True)
class RunOptions:
    """Settings of one run. A field left at ``None`` is read from the workflow, then defaulted.

    ``run_id`` names the run; one is generated when it is not given. ``artifacts_path`` is the
    directory that receives ``<run-id>/`` (default ``artifacts``). ``keep_artifacts`` is
    ``on_failure`` (default: a run that passed leaves nothing, a failed one keeps the artifacts
    of what failed), ``always`` or ``never``. ``report_path`` is the directory of the consolidated
    report (default ``report``) and ``report_formats`` its formats out of ``json``, ``html``,
    ``junit`` and ``markdown`` (default ``json`` and ``html``; empty for no report). ``close_programs`` stops, when
    the run ends, the programs its ``open_program`` steps started and no step closed; by default
    they keep running and a later run in this process can close them. ``tags`` limits the run to
    the steps with one of these tags, ``skip_tags`` leaves out the steps with one of these; a step
    without tags always runs. ``report_folder`` is a folder below the report directory, for a run
    whose reports must not replace those of another one.
    """

    run_id: str | None = None
    artifacts_path: str | None = None
    keep_artifacts: str | None = None
    report_path: str | None = None
    report_formats: Sequence[str] | None = None
    close_programs: bool = False
    tags: Sequence[str] = ()
    skip_tags: Sequence[str] = ()
    report_folder: str | None = None


@dataclass(frozen=True)
class _Settings:
    """The settings of a run once options, workflow and defaults are combined."""

    keep: str
    report_path: Path
    report_formats: tuple[str, ...]
    close_programs: bool
    timeout: int | None


@dataclass
class Invocation:
    """A runner execution in progress: where it may write and what its environment adds.

    ``patterns`` are the files the step declared with ``artifacts:``; they are collected when
    the execution ends, if they changed after ``wall_started``. ``in_process`` marks a runner
    called inside this process, whose report repeats the records of its earlier calls.
    """

    result: RunnerResult
    directory: Path | None
    environment: dict[str, str]
    patterns: tuple[str, ...] = ()
    in_process: bool = False
    started: float = field(default_factory=time.monotonic)
    wall_started: float = field(default_factory=time.time)


def _setting(chosen: str | None, yaml_data: Mapping[str, object], key: str, default: str) -> str:
    """Pick a setting: the option, else the workflow's top-level key, else the default."""
    if chosen is not None:
        return chosen
    value = yaml_data.get(key)
    if value is None:
        return default
    if not isinstance(value, str) or not value:
        raise YamlException(f"{key} must be a non-empty string, got: {value!r}")
    return value


def _report_formats(chosen: Sequence[str] | None, yaml_data: Mapping[str, object]) -> tuple[str, ...]:
    """Pick the report formats: the option, else the workflow's ``report_formats``, else the default."""
    value: object = chosen if chosen is not None else yaml_data.get("report_formats")
    if value is None:
        return DEFAULT_REPORT_FORMATS
    if isinstance(value, str) or not isinstance(value, Sequence) or any(item not in REPORT_FORMATS for item in value):
        raise YamlException(f"report_formats must be a list of {', '.join(REPORT_FORMATS)}, got: {value!r}")
    return tuple(str(item) for item in value)


def checked_timeout(value: object, name: str) -> int | None:
    """Return a timeout in seconds, or ``None`` when it is not set. ``name`` is used in the error."""
    if value is None or (isinstance(value, int) and not isinstance(value, bool) and value > 0):
        return value
    raise YamlException(f"{name} must be a whole number of seconds, 1 or more, got: {value!r}")


def _settings(options: RunOptions, yaml_data: Mapping[str, object]) -> _Settings:
    keep = _setting(options.keep_artifacts, yaml_data, "keep_artifacts", KEEP_ON_FAILURE)
    if keep not in KEEP_POLICIES:
        raise YamlException(f"keep_artifacts must be one of {', '.join(KEEP_POLICIES)}, got: {keep!r}")
    report_path = _setting(options.report_path, yaml_data, "report_path", DEFAULT_REPORT_PATH)
    directory = Path(report_path) / slug(options.report_folder) if options.report_folder else Path(report_path)
    return _Settings(keep, directory, _report_formats(options.report_formats, yaml_data),
                     options.close_programs, checked_timeout(yaml_data.get("timeout"), "timeout"))


def _action_of(step: Mapping[str, object]) -> str:
    """Name the action the executor dispatches for a step: its first action key."""
    return next((key for key in ACTION_KEYS if key in step), "none")


def _elapsed_ms(started: float) -> int:
    return int((time.monotonic() - started) * 1000)


_CURRENT: ContextVar[RunSession | None] = ContextVar("test_pioneer_run_session", default=None)


def current_session() -> RunSession | None:
    """Return the session of the ``execute_yaml`` call in progress, if there is one."""
    return _CURRENT.get()


@overload
def step_deadline(step: Mapping[str, object]) -> Deadline | None: ...


@overload
def step_deadline(step: Mapping[str, object], default: int) -> Deadline: ...


def step_deadline(step: Mapping[str, object], default: int | None = None) -> Deadline | None:
    """Return when a step that starts now must end: after its ``timeout`` or with the workflow.

    ``default`` is used for a step without a ``timeout``. The workflow's own limit does not apply
    to a step with ``always_run``, which has to run after that limit has passed.
    """
    seconds = checked_timeout(step.get("timeout", default), "timeout")
    own = Deadline.after(seconds, "the step") if seconds is not None else None
    session = current_session()
    return earliest(own, None if session is None or step.get("always_run") else session.deadline)


class RunSession:
    """Collects what happens between the start and the end of one ``execute_yaml`` call.

    ``deadline`` is when the workflow has used up its ``timeout``, if it has one.
    """

    def __init__(self, yaml_data: Mapping[str, object], options: RunOptions | None = None,
                 workflow: str | None = None) -> None:
        options = options or RunOptions()
        self._settings = _settings(options, yaml_data)
        run_id = checked_run_id(options.run_id) if options.run_id is not None else new_run_id()
        root = _setting(options.artifacts_path, yaml_data, "artifacts_path", DEFAULT_ARTIFACTS_PATH)
        self.result = RunResult(run_id=run_id, workflow=workflow)
        self._store: ArtifactStore | None = ArtifactStore(Path(root), run_id)
        self._started = time.monotonic()
        self.deadline: Deadline | None = None
        self._step: StepResult | None = None
        self._last_attempt: StepResult | None = None
        self._late_secrets = False
        self._errors: list[str] = []
        self._programs_before = dict(process_manager_instance.process_dict)
        self._tokens: tuple[Token[RunSession | None], Token[Callable[[str, str], None] | None]] | None = None

    def __enter__(self) -> None:
        self.result.started_at = utc_now()
        self._started = time.monotonic()
        self._open_store()
        if self._settings.timeout is not None:
            self.deadline = Deadline.after(self._settings.timeout, "the workflow")
        self._tokens = (_CURRENT.set(self), set_step_log_sink(self.log))
        self.log("info", f"Run {self.result.run_id} started: {self.result.workflow or 'inline YAML'}")
        self._check_mask()

    def __exit__(self, exc_type: object, error: BaseException | None, traceback: object) -> None:
        if isinstance(error, KeyboardInterrupt):
            self.result.message = "interrupted"
            self.result.status = Status.CANCELLED
        elif error is not None:
            self.fail(repr(error))
        if self._settings.close_programs:
            for name in process_manager_instance.close_opened_since(self._programs_before):
                self.log("info", f"Program {name!r} was still open and has been closed")
        if self._tokens is not None:
            _CURRENT.reset(self._tokens[0])
            reset_step_log_sink(self._tokens[1])
            self._tokens = None
        self._close()

    def _warn(self, message: str) -> None:
        self.result.warnings.append(message)

    def _check_mask(self) -> None:
        secrets = active_mask()
        warning = f"a secret, or a line of one, is shorter than {MIN_LENGTH} characters and is not masked"
        if secrets is not None and secrets.incomplete and warning not in self.result.warnings:
            self._warn(warning)

    def add_secret(self, secret: str) -> None:
        """Mask a value that a step has just handed over, also in what the run has written so far."""
        add_secret(secret)
        self._late_secrets = True
        self._check_mask()

    def _open_store(self) -> None:
        if self._store is None:
            return
        try:
            self._store.create()
        except RunDirectoryExistsError as error:
            raise YamlException(
                f"run directory already exists: {self._store.run_dir}; choose a new run_id"
            ) from error
        except OSError as error:
            self._warn(f"artifacts are not collected: {error}")
            self._store = None

    def log(self, level: str, message: str) -> None:
        """Add a line to the run's execution log; an error also becomes part of the step's message."""
        message = mask(message)
        if level == "error":
            self._errors.append(message)
        if self._store is None:
            return
        try:
            self._store.log(f"{utc_now()} | {level.upper()} | {message}")
        except OSError as error:
            self._warn(f"the execution log stopped: {error}")
            self._stop_log(self._store)

    def _stop_log(self, store: ArtifactStore) -> None:
        try:
            store.close_log()
        except OSError as error:
            self._warn(f"the execution log was not closed cleanly: {error}")

    def fail(self, message: str | None = None) -> None:
        """Mark the run as failed for a reason that belongs to no step.

        Without a message the reason is the error that was logged last.
        """
        if message is None:
            message = self._errors[-1] if self._errors else "the run failed"
        else:
            self.log("error", message)
        if self.result.message is None:
            self.result.message = message
        self.result.status = Status.ERROR

    def run_step(self, step: Mapping[str, object], call: Callable[[], bool]) -> bool:
        """Run one step through ``call`` and record its outcome; an exception passes through."""
        record = StepResult(str(step.get("name")), _action_of(step), Status.PASSED, started_at=utc_now())
        last, self._last_attempt = self._last_attempt, None
        if last is not None:
            record.attempts, record.started_at = last.attempts + 1, last.started_at
        self.result.steps.append(record)
        self._step, self._errors = record, []
        first_runner = len(self.result.runners)
        started = time.monotonic()
        self.log("info", f"Step {record.name!r} ({record.action}) started")
        try:
            succeeded = call()
            record.status = Status.PASSED if succeeded else Status.FAILED
            if not succeeded and first_runner == len(self.result.runners):
                self._add_runner_that_never_started(step, record)
        except KeyboardInterrupt:
            record.status = Status.CANCELLED
            raise
        except Exception as error:
            record.status = Status.ERROR
            self._errors.append(repr(error))
            raise
        finally:
            self._end_step(record, started, self.result.runners[first_runner:])
            if last is not None:
                record.duration_ms += last.duration_ms
            if record.flaky and last is not None:
                record.message = f"passed on attempt {record.attempts}; before: {last.message or last.status.value}"
        return succeeded

    def retry_step(self) -> None:
        """Set the outcome of the last step aside: the next ``run_step`` is another attempt at it."""
        self._last_attempt = last = self.result.steps.pop()
        for runner in self.result.runners:
            if runner.step == last.name:
                runner.retried = True
        self.log("warning", f"Step {last.name!r} is tried again after attempt {last.attempts}")

    def _add_runner_that_never_started(self, step: Mapping[str, object], record: StepResult) -> None:
        """Give a ``run``/``run_folder`` step that was refused its runner entry, as an error."""
        if record.action not in _RUNNER_ACTIONS:
            return
        now = utc_now()
        self.result.runners.append(RunnerResult(
            runner=str(step.get("with")), script=str(step.get(record.action)), step=record.name,
            status=Status.ERROR, started_at=record.started_at, finished_at=now,
            message="; ".join(self._errors) or "the runner was not started"))

    def _end_step(self, record: StepResult, started: float, runners: list[RunnerResult]) -> None:
        record.status = worst_status([record.status, *(runner.status for runner in runners)])
        record.finished_at = utc_now()
        record.duration_ms = _elapsed_ms(started)
        if record.status is not Status.PASSED:
            record.message = "; ".join(self._errors) or None
        self._step = None
        self.log("info", f"Step {record.name!r} finished: {record.status.value} in {record.duration_ms} ms")

    def cancel(self, steps: Iterable[Mapping[str, object]]) -> None:
        """Record the steps that never ran because the run stopped before them."""
        for step in steps:
            self.result.steps.append(StepResult(str(step.get("name")), _action_of(step), Status.CANCELLED))

    def begin(self, runner: str, script: str, part: int | None = None, artifacts: object = None) -> Invocation:
        """Start recording a runner execution and give it a directory of its own.

        ``part`` numbers the entries of one ``parallel_run`` step. ``artifacts`` is what the step
        declared for this runner, as written in the workflow.
        """
        step = self._step.name if self._step is not None else ""
        record = RunnerResult(runner, script, step, Status.ERROR, started_at=utc_now())
        directory = self._new_runner_dir(runner, step if part is None else f"{step}-{part}")
        environment = {ENV_RUN_ID: self.result.run_id}
        if directory is not None and self._store is not None:
            record.artifact_dir = self._store.relative(directory)
            environment[ENV_ARTIFACT_DIR] = str(directory.resolve())
        self.result.runners.append(record)
        return Invocation(record, directory, environment, as_patterns(artifacts))

    def _new_runner_dir(self, runner: str, label: str) -> Path | None:
        if self._store is None:
            return None
        try:
            return self._store.new_runner_dir(runner, label)
        except OSError as error:
            self._warn(f"no artifact directory for {runner}: {error}")
            return None

    def end(self, invocation: Invocation, status: Status, exit_code: int | None = None,
            message: str | None = None) -> None:
        """Finish recording a runner execution: collect its files, read its report, set its status.

        A runner whose report holds a failed test is ``failed`` even when it exited with 0.
        """
        record = invocation.result
        self._gather(invocation)
        failed = sum(1 for case in record.cases if case.status is not Status.PASSED)
        if failed and status is Status.PASSED:
            status, message = Status.FAILED, f"{failed} of {len(record.cases)} recorded test(s) failed"
        record.status, record.exit_code, record.message = status, exit_code, message
        record.finished_at = utc_now()
        record.duration_ms = _elapsed_ms(invocation.started)
        level = "info" if status is Status.PASSED else "error"
        detail = f": {message}" if message else ""
        self.log(level, f"Runner {record.runner} ({record.script}) {status.value}{detail}")

    def _gather(self, invocation: Invocation) -> None:
        """Copy the declared files into the runner's directory and read the runner's own report.

        Whatever goes wrong here is a warning: the runner's outcome stands.
        """
        directory, record = invocation.directory, invocation.result
        if directory is None or self._store is None:
            return
        label = f"{record.runner} ({record.script})"
        for warning in collect_files(invocation.patterns, directory, invocation.wall_started):
            self._warn(f"{label}: {warning}")
        self._read_runner_report(self._store, invocation, directory, label)
        self._mask_files(directory, label)

    def _mask_files(self, directory: Path, label: str) -> None:
        """Remove the secrets from the text files below a directory."""
        secrets = active_mask()
        if secrets is None:
            return
        for path in directory.rglob("*"):
            try:
                if path.is_file():
                    secrets.file(path)
            except OSError as error:
                self._warn(f"{label}: secrets may be left in {path.name}, which could not be rewritten: {error}")

    def _read_runner_report(self, store: ArtifactStore, invocation: Invocation, directory: Path,
                            label: str) -> None:
        record = invocation.result
        adapter = find_runner(record.runner)
        if adapter is None or adapter.report is None:
            return
        try:
            parsed = adapter.report.read(directory)
        except (OSError, ValueError) as error:
            self._warn(f"{label}: the runner report could not be read: {error}")
            return
        if parsed is not None:
            in_process = invocation.in_process
            record.cases = in_process_records.new_cases(record.runner, parsed) if in_process else parsed.cases
            record.report = store.relative(parsed.source)

    def reject(self, runner: str, script: str, message: str) -> None:
        """Record a runner execution that could not start; the caller has already logged why."""
        now = utc_now()
        step = self._step.name if self._step is not None else ""
        self.result.runners.append(RunnerResult(
            runner, script, step, Status.ERROR, started_at=now, finished_at=now, message=message))

    def _close(self) -> None:
        result = self.result
        # result.status already holds what fail() or an interruption set; the steps can only worsen it.
        result.status = worst_status([result.status, *(step.status for step in result.steps)])
        result.finished_at = utc_now()
        result.duration_ms = _elapsed_ms(self._started)
        self.log("info", f"Run {result.run_id} finished: {result.status.value}")
        store = self._store
        if store is not None:
            self._stop_log(store)
            if self._late_secrets:
                self._mask_files(store.run_dir, "the run")
            self._settle_artifacts(store)
        mask_result(result)
        self._write_reports()
        if store is not None and result.artifact_dir is not None:
            self._write_manifest(store)

    def _settle_artifacts(self, store: ArtifactStore) -> None:
        """Apply the keep policy and list what is kept."""
        # What a step left behind before a later attempt passed shows why it is flaky.
        failed = self.result.status is not Status.PASSED or bool(self.result.flaky_steps())
        keep = self._settings.keep
        keep_run = keep == KEEP_ALWAYS or (keep == KEEP_ON_FAILURE and failed)
        try:
            if not keep_run:
                for runner in self.result.runners:
                    runner.artifact_dir = runner.report = None
                store.remove_run()
                return
            for runner in self.result.runners:
                self._settle_runner(store, runner)
            self.result.artifact_dir = str(store.run_dir)
        except OSError as error:
            self._warn(f"artifact collection failed: {error}")

    def _write_reports(self) -> None:
        settings = self._settings
        try:
            write_reports(self.result, settings.report_path, settings.report_formats)
        except (OSError, ValueError) as error:
            self.result.reports = []
            self._warn(f"the report was not written: {error}")

    def _write_manifest(self, store: ArtifactStore) -> None:
        try:
            store.write_manifest(self.result)
        except OSError as error:
            self._warn(f"the manifest was not written: {error}")

    def _settle_runner(self, store: ArtifactStore, runner: RunnerResult) -> None:
        if runner.artifact_dir is None:
            return
        directory = store.run_dir / runner.artifact_dir
        try:
            if self._settings.keep == KEEP_ALWAYS or runner.status is not Status.PASSED:
                runner.artifacts = store.collect(directory)
            else:
                store.remove(directory)
                runner.artifact_dir = runner.report = None
        except OSError as error:
            self._warn(f"artifact collection failed for {runner.runner} ({runner.script}): {error}")


@contextmanager
def _environment(values: Mapping[str, str]) -> Iterator[None]:
    """Set environment variables for the length of the block, then put the old values back."""
    previous = {name: os.environ.get(name) for name in values}
    os.environ.update(values)
    try:
        yield
    finally:
        for name, old in previous.items():
            if old is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = old


@contextmanager
def in_process_runner(runner: str, script: str, artifacts: object = None,
                      environment: Mapping[str, str] | None = None) -> Iterator[None]:
    """Record a runner call made in this process: its timing, its outcome and what it prints.

    The runner sees ``TEST_PIONEER_RUN_ID`` and ``TEST_PIONEER_ARTIFACT_DIR`` while it runs.
    ``artifacts`` is the step's ``artifacts`` value and ``environment`` the variables of its
    ``env``. Outside ``execute_yaml`` only these are set. A failed action of the script makes the
    execution ``failed``, as the exit status of a sub-process does.
    """
    session = current_session()
    if session is None:
        with _environment(environment or {}):
            yield
        return
    invocation = session.begin(runner, script, artifacts=artifacts)
    invocation.in_process = True
    status, message = Status.PASSED, None
    try:
        with _environment({**(environment or {}), **invocation.environment}), \
                tee_output(invocation.directory), count_failures(runner) as failures:
            yield
            failed = failures()
        if failed:
            status, message = Status.FAILED, f"{failed} action(s) failed"
    except KeyboardInterrupt:
        status = Status.CANCELLED
        raise
    except Exception as error:
        # A failed action is counted, not raised, so an exception here means that the call
        # could not be completed.
        status, message = Status.ERROR, repr(error)
        raise
    finally:
        session.end(invocation, status, message=message)
