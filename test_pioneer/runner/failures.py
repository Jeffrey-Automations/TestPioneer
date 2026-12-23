"""Count the actions that fail while a runner is called inside this process.

A runner records a failed action and goes on with the next one, so its call returns the same way
whether its script passed or not. As a sub-process it turns the failures into its exit status; a
call has none. The counters here look where each runner's own command line looks.
"""
from __future__ import annotations

from collections.abc import Callable, Iterator, Mapping
from contextlib import AbstractContextManager, ExitStack, contextmanager
from dataclasses import replace
from importlib import import_module
from types import MappingProxyType

from test_pioneer.logging.loggin_instance import test_pioneer_logger

FailureCount = Callable[[], int]
FailureCounter = Callable[[], AbstractContextManager[FailureCount]]


class _CountingReporter:
    """Passes everything on to an executor's own reporter and counts the actions that raised."""

    def __init__(self, delegate: object) -> None:
        self._delegate = delegate
        # One entry per failure: unlike ``+= 1``, appending is safe when a script uses threads.
        self._failures: list[None] = []

    def __getattr__(self, name: str) -> object:
        return getattr(self._delegate, name)

    def on_failure(self, action: object, error: Exception) -> None:
        """Count one failed action."""
        self._failures.append(None)
        self._delegate.on_failure(action, error)  # type: ignore[attr-defined]

    def count(self) -> int:
        """How many actions raised so far."""
        return len(self._failures)


@contextmanager
def _reported(package: str) -> Iterator[FailureCount]:
    """Count what the executor of a runner built on ``je_action_core`` reports as failed."""
    executor = import_module(package).executor
    settings = executor.settings
    reporter = _CountingReporter(settings.reporter)
    executor.settings = replace(settings, reporter=reporter)
    try:
        yield reporter.count
    finally:
        executor.settings = settings


@contextmanager
def _api_failures() -> Iterator[FailureCount]:
    """Count the failed actions and the failed requests: APITestka keeps the second in its record only."""
    record = import_module("je_api_testka").test_record_instance
    before = len(record.error_record_list)
    with _reported("je_api_testka") as raised:
        yield lambda: raised() + max(len(record.error_record_list) - before, 0)


@contextmanager
def _file_failures() -> Iterator[FailureCount]:
    executor = import_module("automation_file").executor
    before = executor.failure_count
    yield lambda: executor.failure_count - before


@contextmanager
def _gui_failures() -> Iterator[FailureCount]:
    recorded = import_module("je_auto_control.utils.executor.action_executor").recorded_failures
    before = recorded()
    yield lambda: max(recorded() - before, 0)


def _nothing() -> int:
    return 0


_COUNTERS: Mapping[str, FailureCounter] = MappingProxyType({
    "web-runner": lambda: _reported("je_web_runner"),
    "load-runner": lambda: _reported("je_load_density"),
    "api-runner": _api_failures,
    "file-runner": _file_failures,
    "gui-runner": _gui_failures,
})


@contextmanager
def count_failures(runner: str) -> Iterator[FailureCount]:
    """Count the failures of ``runner`` while the block runs; the value given returns the count so far.

    A runner whose failures cannot be counted, for example because a release of it moved the
    counter, is logged and counted as 0: its script still runs and its report is still read.
    """
    counter = _COUNTERS.get(runner)
    if counter is None:
        yield _nothing
        return
    with ExitStack() as stack:
        try:
            count = stack.enter_context(counter())
        except (ImportError, AttributeError, TypeError) as error:
            test_pioneer_logger.warning("Failed actions of %s are not counted: %r", runner, error)
            count = _nothing
        yield count
