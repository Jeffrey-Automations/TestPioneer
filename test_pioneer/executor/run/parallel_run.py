"""The ``parallel_run`` step: start one runner sub-process per script and wait for all of them."""
import shutil
import sys
from collections import deque
from collections.abc import Iterator, Mapping
from pathlib import Path

from test_pioneer.artifacts.session import current_session, step_deadline
from test_pioneer.executor.run.runner_process import (
    RunnerProcess,
    RunnerRequest,
    start_runner_process,
    wait_for_processes,
)
from test_pioneer.logging.loggin_instance import step_log_check, test_pioneer_logger
from test_pioneer.runner.adapter import RunnerAdapter
from test_pioneer.runner.registry import find_runner
from test_pioneer.utils.package.check import is_installed, not_installed
from test_pioneer.variables.expansion import step_environment


def _log_error(enable_logging: bool, message: str) -> None:
    step_log_check(
        enable_logging=enable_logging,
        logger=test_pioneer_logger,
        level="error",
        message=message,
    )


def _validate_parallel_inputs(
    parallel_run_dict: Mapping[str, object],
    enable_logging: bool,
) -> tuple[list[str], list[str], int | None] | None:
    """Return (runners, scripts, max_parallel) if valid, else None."""
    runner_list = parallel_run_dict.get("runners", [])
    script_path_list = parallel_run_dict.get("scripts", [])
    if not isinstance(runner_list, list) or not isinstance(script_path_list, list):
        _log_error(enable_logging, "The 'runners' and 'scripts' of parallel_run must be lists")
        return None
    if len(runner_list) != len(script_path_list):
        _log_error(enable_logging, "The number of runners and scripts is not equal")
        return None

    limit = parallel_run_dict.get("max_parallel")
    if limit is not None and (not isinstance(limit, int) or isinstance(limit, bool) or limit < 1):
        _log_error(enable_logging, f"The 'max_parallel' parameter must be a whole number, 1 or more, got: {limit!r}")
        return None
    return runner_list, script_path_list, limit


def _find_runner(name: object) -> RunnerAdapter | None:
    return find_runner(name) if isinstance(name, str) else None


def _missing_package(runner_list: list[str]) -> RunnerAdapter | None:
    """Return a runner of the step whose package is not installed."""
    adapters = [adapter for adapter in map(_find_runner, runner_list) if adapter is not None]
    return next((adapter for adapter in adapters if not is_installed(adapter.package)), None)


def _resolve_executor_path(executor_path: object, enable_logging: bool) -> str | None:
    """Pick a usable Python executor, or None (logged) when there is none."""
    if executor_path is not None and not isinstance(executor_path, str):
        _log_error(enable_logging, f"The 'executor_path' parameter must be str, got: {executor_path}")
        return None
    resolved: str | None = executor_path or sys.executable
    if resolved == "py.exe" or not resolved:
        resolved = shutil.which("python3") or shutil.which("python")
    if not resolved:
        _log_error(enable_logging, "No Python executable was found to start the runners with")
    return resolved or None


def _requests(step: Mapping[str, object], declared: object, runner_list: list[str],
              script_path_list: list[str]) -> list[RunnerRequest]:
    """Pair each runner with its script and with the artifacts declared at the same position."""
    environment = step_environment(step)
    patterns = declared if isinstance(declared, list) else []
    return [
        RunnerRequest(runner, script, part, patterns[part - 1] if part <= len(patterns) else None, environment)
        for part, (runner, script) in enumerate(zip(runner_list, script_path_list, strict=True), start=1)
    ]


def _reject(runner: str, script: str, message: str, enable_logging: bool) -> None:
    """Log why a script is skipped and, inside a run, record it as a runner error."""
    _log_error(enable_logging, message)
    session = current_session()
    if session is not None:
        session.reject(str(runner), str(script), message)


def _start_processes(pending: deque[RunnerRequest], executor_path: str,
                     enable_logging: bool) -> Iterator[RunnerProcess]:
    """Take the requests off ``pending`` one by one and start each when the next process is asked for."""
    while pending:
        request = pending.popleft()
        adapter = _find_runner(request.runner)
        if adapter is None:
            _reject(request.runner, request.script, f"Unknown runner type: {request.runner}", enable_logging)
            continue

        script_path = Path(request.script).resolve()
        if not script_path.is_file():
            _reject(request.runner, request.script, f"Script file does not exist: {request.script}", enable_logging)
            continue

        try:
            yield start_runner_process(adapter.command(executor_path, script_path), request)
        except OSError as error:
            _log_error(enable_logging, f"Failed to start process for {script_path}: {error}")


def parallel_run(step: Mapping[str, object], enable_logging: bool = False) -> bool:
    """
    Run multiple scripts in parallel using different runners.
    使用不同的 runner 平行執行多個腳本。

    Args:
        step (dict): Dictionary containing 'parallel_run' with keys:
                     包含 'parallel_run' 的字典，需包含以下鍵：
                     - runners (list[str]): Runner types 執行器類型
                     - scripts (list[str]): Script paths 腳本路徑
                     - executor_path (str, optional): Python executor path Python 執行器路徑
                     - max_parallel (int, optional): How many may run at once 同時執行的數量上限
                     and optionally 'timeout', in seconds, for all of them together.
                     以及可選的 'timeout'（秒），限制全部腳本的總時間。
        enable_logging (bool): Whether to enable logging. 是否啟用日誌紀錄

    Returns:
        bool: True if success, False otherwise.
              成功回傳 True，失敗回傳 False
    """
    settings = step.get("parallel_run")
    if not isinstance(settings, dict):
        _log_error(enable_logging, "parallel_run tag needs to be defined as an argument")
        return False
    validated = _validate_parallel_inputs(settings, enable_logging)
    if validated is None:
        return False
    runner_list, script_path_list, limit = validated

    # Another interpreter has packages of its own, and a runner missing there exits with an error.
    missing = None if settings.get("executor_path") else _missing_package(runner_list)
    if missing is not None:
        _log_error(enable_logging, not_installed(missing.name, missing.package))
        return False

    executor_path = _resolve_executor_path(settings.get("executor_path"), enable_logging)
    if executor_path is None:
        return False

    pending = deque(_requests(step, settings.get("artifacts"), runner_list, script_path_list))
    deadline = step_deadline(step)
    # A runner that is stopped by the deadline is recorded as an error, which is the step's status
    # too; like any other runner that fails, it does not stop the steps after this one.
    in_time = wait_for_processes(_start_processes(pending, executor_path, enable_logging), deadline, limit)
    if deadline is not None and not in_time:
        for request in pending:
            _reject(request.runner, request.script, f"not started: {deadline.message}", enable_logging)
    return True
