"""The ``wait_for`` step: wait until a URL answers, a port accepts connections or a file exists."""
from __future__ import annotations

import http.client
import socket
import time
from collections.abc import Callable, Mapping
from pathlib import Path
from urllib.parse import urlsplit

from test_pioneer.artifacts.session import step_deadline
from test_pioneer.executor.time.deadline import Deadline
from test_pioneer.logging.loggin_instance import step_log_check, test_pioneer_logger

DEFAULT_TIMEOUT_SECONDS = 60
WAIT_FOR_TARGETS: tuple[str, ...] = ("url", "port", "file")
_DEFAULT_HOST = "127.0.0.1"
_PAUSE_SECONDS = 0.5
# One attempt must not use up the whole time when the other side accepts and then says nothing.
_ATTEMPT_SECONDS = 5.0
_FIRST_FAILING_STATUS = 400

# Tries once, within the given number of seconds; returns None when ready, else what is missing.
Check = Callable[[float], str | None]


def _log(enable_logging: bool, level: str, message: str) -> None:
    step_log_check(enable_logging=enable_logging, logger=test_pioneer_logger, level=level, message=message)


def _is_number(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _url_check(target: Mapping[str, object]) -> Check:
    """Check that an HTTP or HTTPS URL answers with ``status``, or by default with less than 400."""
    parts = urlsplit(str(target["url"]))
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise ValueError(f"'url' must be an http or https URL, got: {target['url']}")
    expected = target.get("status")
    if expected is not None and not _is_number(expected):
        raise ValueError(f"'status' must be a number, got: {expected}")
    host, port = parts.hostname, parts.port
    resource = (parts.path or "/") + (f"?{parts.query}" if parts.query else "")
    # Certificates are verified: HTTPSConnection uses the default context.
    connect = http.client.HTTPSConnection if parts.scheme == "https" else http.client.HTTPConnection  # nosemgrep

    def check(seconds: float) -> str | None:
        connection = connect(host, port, timeout=seconds)
        try:
            connection.request("GET", resource)
            status = connection.getresponse().status
        except (OSError, http.client.HTTPException) as error:
            return repr(error)
        finally:
            connection.close()
        ready = status == expected if expected is not None else status < _FIRST_FAILING_STATUS
        return None if ready else f"status {status}"
    return check


def _port_check(target: Mapping[str, object]) -> Check:
    """Check that ``host`` (this machine by default) accepts a TCP connection on ``port``."""
    port, host = target["port"], target.get("host", _DEFAULT_HOST)
    if not isinstance(port, int) or isinstance(port, bool) or not isinstance(host, str):
        raise ValueError(f"'port' must be a number and 'host' a string, got: {port}, {host}")

    def check(seconds: float) -> str | None:
        try:
            with socket.create_connection((host, port), timeout=seconds):
                return None
        except (OSError, OverflowError) as error:
            return repr(error)
    return check


def _file_check(target: Mapping[str, object]) -> Check:
    """Check that a file or folder exists, relative to the working directory."""
    path = target["file"]
    if not isinstance(path, str) or not path:
        raise ValueError(f"'file' must be a path, got: {path}")

    def check(_seconds: float) -> str | None:
        return None if Path(path).exists() else "it does not exist"
    return check


_CHECKS: Mapping[str, Callable[[Mapping[str, object]], Check]] = {
    "url": _url_check, "port": _port_check, "file": _file_check,
}


def _chosen_check(target: object) -> tuple[str, Check]:
    """Return what is waited for, in words, and its check. Raises ``ValueError`` for a wrong target."""
    if not isinstance(target, dict):
        raise ValueError(f"'wait_for' must be a mapping with one of {', '.join(WAIT_FOR_TARGETS)}, got: {target}")
    kinds = [kind for kind in WAIT_FOR_TARGETS if kind in target]
    if len(kinds) != 1:
        raise ValueError(f"'wait_for' needs exactly one of {', '.join(WAIT_FOR_TARGETS)}")
    return f"{kinds[0]} {target[kinds[0]]}", _CHECKS[kinds[0]](target)


def _poll(check: Check, deadline: Deadline) -> str | None:
    """Try until the check succeeds or the time is up; return the last problem in that case."""
    while True:
        # The first attempt is made even when no time is left, so the problem can be named.
        problem = check(min(_ATTEMPT_SECONDS, max(deadline.remaining(), 0.1)))
        if problem is None or deadline.expired():
            return problem
        time.sleep(min(_PAUSE_SECONDS, deadline.remaining()))


def wait_until_ready(step: Mapping[str, object], enable_logging: bool = False) -> bool:
    """
    Wait until the target of a ``wait_for`` step is ready.
    等待 ``wait_for`` 步驟指定的目標就緒。

    Args:
        step (Mapping): Holds 'wait_for' with one of 'url', 'port' or 'file', and optionally 'timeout'.
                        包含 'wait_for'（'url'、'port'、'file' 擇一）以及可選的 'timeout'。
        enable_logging (bool): Whether to enable logging. 是否啟用日誌紀錄。

    Returns:
        bool: True once the target is ready, False when it is not in time or is not valid.
              就緒時回傳 True；逾時或設定無效時回傳 False。
    """
    try:
        name, check = _chosen_check(step.get("wait_for"))
    except ValueError as error:
        _log(enable_logging, "error", str(error))
        return False
    _log(enable_logging, "info", f"Wait for {name}")
    deadline = step_deadline(step, default=DEFAULT_TIMEOUT_SECONDS)
    problem = _poll(check, deadline)
    if problem is not None:
        _log(enable_logging, "error", f"{deadline.message}: {name} is not ready: {problem}")
        return False
    return True
