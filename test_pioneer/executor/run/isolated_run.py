"""``run`` and ``run_folder`` steps whose runner is a sub-process instead of a call in this one.

A runner that another package adds has no other way to be called.
A call in this process cannot be stopped, so a step with a time limit, its own or the workflow's,
runs this way, and so does one with ``isolated: true``. The exit status of the runner then tells
whether its script failed, with or without a report. Each script is one runner execution.
"""
from __future__ import annotations

import sys
from collections.abc import Mapping
from pathlib import Path

from test_pioneer.artifacts.session import step_deadline
from test_pioneer.executor.run.runner_process import RunnerRequest, start_runner_process, wait_for_processes
from test_pioneer.executor.time.deadline import Deadline
from test_pioneer.logging.loggin_instance import step_log_check, test_pioneer_logger
from test_pioneer.runner.adapter import RunnerAdapter
from test_pioneer.runner.registry import find_runner, plugin_runners
from test_pioneer.utils.package.check import is_installed, not_installed
from test_pioneer.variables.expansion import step_environment


def _error(enable_logging: bool, message: str) -> None:
    step_log_check(enable_logging=enable_logging, logger=test_pioneer_logger, level="error", message=message)


def runs_isolated(step: Mapping[str, object]) -> bool:
    """True when the runner of this step has to be a sub-process."""
    if step.get("isolated") or step_deadline(step) is not None:
        return True
    tag = step.get("with")
    return isinstance(tag, str) and tag in plugin_runners()


def _runner(step: Mapping[str, object], enable_logging: bool) -> RunnerAdapter | None:
    tag = step.get("with")
    adapter = find_runner(tag) if isinstance(tag, str) else None
    if adapter is None:
        _error(enable_logging, f"Invalid runner tag: {tag}")
        return None
    if not is_installed(adapter.package):
        _error(enable_logging, not_installed(adapter.name, adapter.package))
        return None
    return adapter


def _scripts(action: str, path: object, enable_logging: bool) -> list[Path]:
    """Return the scripts of the step, in name order for a folder; an empty list is already logged."""
    if not isinstance(path, str):
        _error(enable_logging, f"'{action}' parameter must be a string, got: {path}")
        return []
    target = Path(path)
    if action == "run":
        if target.is_file():
            return [target]
        _error(enable_logging, f"File does not exist: {path}")
        return []
    scripts = sorted(target.glob("*.json")) if target.is_dir() else []
    if not scripts:
        _error(enable_logging, f"Folder does not exist or contains no JSON files: {path}")
    return scripts


def _run_script(adapter: RunnerAdapter, request: RunnerRequest, deadline: Deadline | None,
                enable_logging: bool) -> bool:
    """Run one script to its end. False when it could not start or was stopped by the deadline."""
    try:
        child = start_runner_process(adapter.command(sys.executable, Path(request.script).resolve()), request)
    except OSError as error:
        _error(enable_logging, f"Failed to start process for {request.script}: {error}")
        return False
    return wait_for_processes([child], deadline)


def run_isolated(step: Mapping[str, object], action: str, enable_logging: bool = False) -> bool:
    """
    Run the script of a ``run`` step, or every script of a ``run_folder`` step, as a sub-process.
    以子程序執行 ``run`` 步驟的腳本，或 ``run_folder`` 步驟的每一個腳本。

    Args:
        step (Mapping): The step, with 'with' and optionally 'timeout' and 'artifacts'.
                        步驟內容，包含 'with' 以及可選的 'timeout' 與 'artifacts'。
        action (str): "run" or "run_folder". "run" 或 "run_folder"。
        enable_logging (bool): Whether to enable logging. 是否啟用日誌紀錄。

    Returns:
        bool: True when every script ran to its end, whatever its result; False otherwise.
              每個腳本都執行到結束時回傳 True（不論測試結果），否則回傳 False。
    """
    adapter = _runner(step, enable_logging)
    if adapter is None:
        return False
    scripts = _scripts(action, step.get(action), enable_logging)
    # One deadline for the whole step, however many scripts it has.
    deadline = step_deadline(step)
    for number, script in enumerate(scripts, start=1):
        part = None if action == "run" else number
        request = RunnerRequest(adapter.name, script.as_posix(), part, step.get("artifacts"), step_environment(step))
        if not _run_script(adapter, request, deadline, enable_logging):
            return False
    return bool(scripts)
