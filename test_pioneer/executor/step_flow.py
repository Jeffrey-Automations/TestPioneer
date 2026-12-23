"""What decides whether a step runs: a failure or a timeout before it, and its own flow settings."""
from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence

from test_pioneer.artifacts.session import RunSession, checked_timeout
from test_pioneer.models.result import Status
from test_pioneer.utils.exception.exceptions import YamlException

Step = Mapping[str, object]
FLAGS: tuple[str, ...] = ("always_run", "continue_on_error", "isolated")


def _retries_of(step: Step) -> int:
    """Return how often a step may be tried again after it failed."""
    value = step.get("retry", 0)
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise YamlException(f"retry of step {step.get('name')!r} must be a whole number, 0 or more, got: {value!r}")
    return value


def check_flow_settings(steps: Sequence[Step]) -> None:
    """Raise ``YamlException`` for a flow setting whose value cannot be used."""
    for step in steps:
        checked_timeout(step.get("timeout"), f"timeout of step {step.get('name')!r}")
        _retries_of(step)
        for flag in FLAGS:
            if not isinstance(step.get(flag, False), bool):
                raise YamlException(f"{flag} of step {step.get('name')!r} must be true or false, got: {step[flag]!r}")


class StepFlow:  # pylint: disable=too-few-public-methods  # one entry point over shared state
    """Runs the steps in order and stops at the first one that fails.

    A step with ``continue_on_error`` does not stop the ones after it, and a step with
    ``always_run`` runs although an earlier one stopped the run or the workflow timed out. Both
    leave the result alone: a step that failed still fails the run. A step with ``retry`` failed
    when its last attempt did.
    """

    def __init__(self, session: RunSession, dispatch: Callable[[Step], bool]) -> None:
        self._session = session
        self._dispatch = dispatch
        self._stopped = False
        self._error: Exception | None = None

    def run(self, steps: Sequence[Step]) -> None:
        """Run ``steps``; an exception that stopped the run is raised once the last step is done."""
        done = 0
        try:
            for step in steps:
                self._run_or_cancel(step)
                done += 1
        finally:
            # Only an interruption leaves steps over; the one it hit is recorded already.
            self._session.cancel(steps[done + 1:])
        if self._error is not None:
            raise self._error

    def _run_or_cancel(self, step: Step) -> None:
        if not step.get("always_run") and (self._stopped or self._out_of_time()):
            self._session.cancel([step])
            return
        succeeded, error = self._attempt(step)
        for _ in range(_retries_of(step)):
            # A failed test does not stop the run, so the recorded status tells, not ``succeeded``.
            if self._session.result.steps[-1].status is Status.PASSED or self._no_time_for(step):
                break
            self._session.retry_step()
            succeeded, error = self._attempt(step)
        if not succeeded and not step.get("continue_on_error"):
            self._stopped = True
            self._error = self._error or error

    def _attempt(self, step: Step) -> tuple[bool, Exception | None]:
        """Run a step once and say whether the run may go on, with the exception that ended it."""
        try:
            return self._session.run_step(step, lambda: self._dispatch(step)), None
        except Exception as error:  # noqa: BLE001  # pylint: disable=broad-exception-caught  # run() raises it
            return False, error

    def _no_time_for(self, step: Step) -> bool:
        """Whether the workflow has used up its time, which a step with ``always_run`` ignores."""
        return not step.get("always_run") and self._out_of_time()

    def _out_of_time(self) -> bool:
        """Record, once, that the workflow has used up its time."""
        deadline = self._session.deadline
        if deadline is None or not deadline.expired():
            return False
        self._session.fail(deadline.message)
        self._stopped = True
        return True
