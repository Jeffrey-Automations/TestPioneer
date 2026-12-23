"""One runner sub-process and what is recorded about it, and the wait for one or several of them.

Inside ``execute_yaml`` the process gets the artifact environment, writes its output to
``stdout.log`` and ``stderr.log`` in its artifact directory (still shown on the console), and its
exit code and timing go into the run result. Outside ``execute_yaml`` it is started as it always
was, with the parent's streams.
"""
from __future__ import annotations

import os
import subprocess
import sys
import time
from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from itertools import islice
from pathlib import Path
from typing import BinaryIO

import psutil

from test_pioneer.artifacts.capture import STDERR_LOG, STDOUT_LOG, LogEcho, drop_if_empty
from test_pioneer.artifacts.session import Invocation, RunSession, current_session
from test_pioneer.executor.run.process_manager import process_manager
from test_pioneer.executor.time.deadline import Deadline
from test_pioneer.logging.loggin_instance import test_pioneer_logger
from test_pioneer.models.result import Status
from test_pioneer.process.execute_process import kill_process_tree

_POLL_SECONDS = 0.1


@dataclass(frozen=True)
class RunnerRequest:
    """A runner and its script, its position in a step that has several, and its artifacts.

    ``script`` and ``artifacts`` are kept as the workflow wrote them. ``environment`` holds the
    variables that the step adds.
    """

    runner: str
    script: str
    part: int | None
    artifacts: object = None
    environment: Mapping[str, str] = field(default_factory=dict)


@dataclass(eq=False)
class RunnerProcess:
    """A started runner process with its log files and its entry in the run result."""

    process: subprocess.Popen[bytes]
    session: RunSession | None = None
    invocation: Invocation | None = None
    handles: list[BinaryIO] = field(default_factory=list)
    echoes: list[LogEcho] = field(default_factory=list)

    def pump(self) -> None:
        """Copy the output written so far onto this process's console."""
        for echo in self.echoes:
            echo.pump()

    def finished(self) -> bool:
        """True once the process has exited."""
        self.process.poll()
        return self.process.returncode is not None

    def _release(self) -> None:
        for handle in self.handles:
            handle.close()
        for echo in self.echoes:
            echo.close()
            drop_if_empty(echo.path)
        self.handles, self.echoes = [], []

    def close(self) -> None:
        """Record the exit code of a finished process: zero passed, anything else failed."""
        self._release()
        if self.session is None or self.invocation is None:
            return
        code = self.process.returncode
        if code == 0:
            self.session.end(self.invocation, Status.PASSED, exit_code=code)
        else:
            self.session.end(self.invocation, Status.FAILED, exit_code=code, message=f"exit code {code}")

    def stop(self, status: Status, message: str) -> None:
        """Stop a process that is still running, with whatever it started, and record why."""
        try:
            kill_process_tree(self.process.pid)
        except (OSError, psutil.Error) as error:
            test_pioneer_logger.debug("Failed to stop process %s: %s", self.process.pid, error)
        self._release()
        if self.session is not None and self.invocation is not None:
            self.session.end(self.invocation, status, message=message)


def _collect_finished(running: list[RunnerProcess]) -> list[RunnerProcess]:
    """Close the processes that have ended and return the ones that have not."""
    still_running = []
    for child in running:
        child.pump()
        if child.finished():
            process_manager.remove_process(child.process)
            child.close()
        else:
            still_running.append(child)
    return still_running


def _stop_all(running: list[RunnerProcess], status: Status, message: str) -> None:
    for child in running:
        process_manager.remove_process(child.process)
        child.stop(status, message)


def _start_more(children: Iterator[RunnerProcess], room: int | None) -> list[RunnerProcess]:
    """Take up to ``room`` processes, or all of them, from ``children``."""
    started = list(islice(children, room))
    for child in started:
        process_manager.add_process(child.process)
    return started


def wait_for_processes(children: Iterable[RunnerProcess], deadline: Deadline | None = None,
                       limit: int | None = None) -> bool:
    """Wait until every process has ended. False when ``deadline`` passed first; the rest is stopped.

    ``children`` can start each process when it is asked for it; with a ``limit`` it is asked for
    the next one only while fewer than that many are running.
    """
    source = iter(children)
    running: list[RunnerProcess] = []
    more = True
    try:
        while running or more:
            if deadline is not None and deadline.expired():
                _stop_all(running, Status.ERROR, deadline.message)
                return False
            room = None if limit is None else limit - len(running)
            started = _start_more(source, room)
            more = more and len(started) == room
            running += started
            if running:
                time.sleep(_POLL_SECONDS)
            running = _collect_finished(running)
    except BaseException:
        # The wait was interrupted: do not leave runners behind.
        _stop_all(running, Status.CANCELLED, "interrupted")
        raise
    return True


def _open_logs(directory: Path | None) -> tuple[list[BinaryIO], list[LogEcho]]:
    """Open the two log files of a sub-process and the echoes that copy them to the console."""
    if directory is None:
        return [], []
    handles: list[BinaryIO] = []
    echoes: list[LogEcho] = []
    try:
        for name, stream in ((STDOUT_LOG, sys.stdout), (STDERR_LOG, sys.stderr)):
            handles.append((directory / name).open("wb"))
            echoes.append(LogEcho(directory / name, stream))
    except OSError as error:
        test_pioneer_logger.debug("Output is not captured in %s: %s", directory, error)
        _close_all(handles, echoes)
        return [], []
    return handles, echoes


def _close_all(handles: list[BinaryIO], echoes: list[LogEcho]) -> None:
    for handle in handles:
        handle.close()
    for echo in echoes:
        echo.close()


def _spawn(commands: list[str], environment: Mapping[str, str] | None = None,
           logs: Sequence[BinaryIO] = ()) -> subprocess.Popen[bytes]:
    """Start the process; without ``logs`` and ``environment`` it inherits this process's.

    The command is an argument list, never a shell string.
    """
    stdout, stderr = logs if logs else (None, None)
    # commands is [python, "-m", <package of a registered runner>, "--execute_file", <script>]:
    # no shell reads it, and the package name comes from the registry, not from the workflow.
    # The caller waits for the process and closes its streams, so it is not used as a context manager.
    return subprocess.Popen(  # nosec B603  # nosemgrep  # pylint: disable=consider-using-with
        commands, stdout=stdout, stderr=stderr, env=environment)


def start_runner_process(commands: list[str], request: RunnerRequest) -> RunnerProcess:
    """Start the runner of ``request`` with ``commands``. Raises ``OSError`` if it cannot start."""
    session = current_session()
    if session is None:
        return RunnerProcess(_spawn(commands, {**os.environ, **request.environment} if request.environment else None))
    invocation = session.begin(request.runner, request.script, request.part, request.artifacts)
    handles, echoes = _open_logs(invocation.directory)
    try:
        process = _spawn(commands, {**os.environ, **request.environment, **invocation.environment}, handles)
    except OSError as error:
        _close_all(handles, echoes)
        session.end(invocation, Status.ERROR, message=f"could not start: {error}")
        raise
    return RunnerProcess(process, session, invocation, handles, echoes)
