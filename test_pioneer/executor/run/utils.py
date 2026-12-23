"""Find the function that runs a script inside this process, for a ``run`` or ``run_folder`` step."""
from __future__ import annotations

import os
from collections.abc import Callable, Mapping
from importlib import import_module
from typing import cast

from test_pioneer.logging.loggin_instance import step_log_check, test_pioneer_logger
from test_pioneer.runner.adapter import RunnerAdapter
from test_pioneer.runner.registry import RUNNERS
from test_pioneer.utils.exception.exceptions import ExecutorException
from test_pioneer.utils.exception.tags import can_not_run_gui_error
from test_pioneer.utils.package.check import is_installed

RunnerCall = Callable[[object], object]

# execute_files takes the paths of action files, execute_action the content of one.
_ENTRY_POINTS: Mapping[str, str] = {"run": "execute_action", "run_folder": "execute_files"}


def _log_error(enable_logging: bool, message: str) -> None:
    step_log_check(enable_logging=enable_logging, logger=test_pioneer_logger, level="error", message=message)


def _resolve_with_tag(step: Mapping[str, object], enable_logging: bool) -> str | None:
    """Validate and return the 'with' tag, or None if invalid."""
    with_tag = step.get("with")
    if with_tag is None:
        _log_error(enable_logging, "Step requires 'with' tag")
        return None
    if not isinstance(with_tag, str):
        _log_error(enable_logging, f"The 'with' parameter must be str, got: {with_tag}")
        return None
    return with_tag


def _load_runner(adapter: RunnerAdapter, entry_point: str) -> RunnerCall:
    """Import the package of one runner, and only that one: the others may not be installed."""
    if adapter.optional and not is_installed(adapter.package):
        raise ExecutorException(can_not_run_gui_error)
    # Prevent monkey patching in locust
    # 避免 locust monkey patch
    os.environ["LOCUST_SKIP_MONKEY_PATCH"] = "1"
    try:
        package = import_module(adapter.package)
    except ModuleNotFoundError as error:
        if error.name != adapter.package:
            raise
        raise ExecutorException(f"Please install {adapter.name}: {adapter.package}") from error
    return cast(RunnerCall, getattr(package, entry_point))


def select_with_runner(step: Mapping[str, object], enable_logging: bool,
                       mode: str = "run") -> tuple[bool, RunnerCall | None]:
    """
    Select the appropriate runner function based on 'with' tag and mode.
    根據 'with' 標籤與 mode 選擇合適的 runner 函式。

    Returns:
        tuple[bool, RunnerCall | None]:
            - bool: True if a runner was resolved.
            - RunnerCall or None: The runner function, or None if not found.
    """
    with_tag = _resolve_with_tag(step, enable_logging)
    if with_tag is None:
        return False, None

    step_log_check(enable_logging=enable_logging, logger=test_pioneer_logger, level="info",
                   message=f"Run with: {with_tag}, path: {step.get(mode)}")
    adapter, entry_point = RUNNERS.get(with_tag), _ENTRY_POINTS.get(mode)
    if adapter is None or entry_point is None:
        _log_error(enable_logging, f"Invalid runner tag: {with_tag}")
        return False, None
    try:
        return True, _load_runner(adapter, entry_point)
    except ExecutorException as error:
        _log_error(enable_logging, f"Run with: {with_tag}, path: {step.get(mode)}, error: {repr(error)}")
        return False, None
