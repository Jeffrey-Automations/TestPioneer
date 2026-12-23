"""The ``open_program`` and ``close_program`` steps."""
from __future__ import annotations

from collections.abc import Mapping

from test_pioneer.logging.loggin_instance import step_log_check, test_pioneer_logger
from test_pioneer.process.execute_process import ExecuteProcess
from test_pioneer.process.process_manager import process_manager_instance
from test_pioneer.variables.expansion import step_environment

_REDIRECT_KEYS = ("redirect_stdout", "redirect_stderr")


def _log(enable_logging: bool, level: str, message: str) -> None:
    step_log_check(enable_logging=enable_logging, logger=test_pioneer_logger, level=level, message=message)


def _text(step: Mapping[str, object], key: str, enable_logging: bool) -> str | None:
    """Return ``step[key]`` when it is a string; otherwise log an error and return None."""
    value = step.get(key)
    if isinstance(value, str):
        return value
    _log(enable_logging, "error", f"The '{key}' parameter must be str, got: {value}")
    return None


def _redirects(step: Mapping[str, object], enable_logging: bool) -> dict[str, str] | None:
    """Return the redirect paths the step sets, by key, or None if one is not a string."""
    redirects: dict[str, str] = {}
    for key in _REDIRECT_KEYS:
        if key not in step:
            continue
        path = _text(step, key, enable_logging)
        if path is None:
            return None
        _log(enable_logging, "info", f"Redirect {key.removeprefix('redirect_')} to: {path}")
        if path:
            redirects[key] = path
    return redirects


def open_program(step: Mapping[str, object], name: str, enable_logging: bool = False) -> bool:
    """
    Open a program using ExecuteProcess and register it in process_manager_instance.
    使用 ExecuteProcess 開啟程式並註冊到 process_manager_instance。

    Args:
        step (dict): Dictionary containing 'open_program' and optional 'redirect_stdout', 'redirect_stderr'.
                     Output that is not redirected is discarded.
                     包含 'open_program' 以及可選的 'redirect_stdout', 'redirect_stderr' 的字典。
                     未重定向的輸出會被捨棄。
        name (str): The key name to register the process in process_manager_instance.
                    在 process_manager_instance 中註冊的名稱。
        enable_logging (bool): Whether to enable logging. 是否啟用日誌紀錄。

    Returns:
        bool: True if success, False otherwise.
              成功回傳 True，失敗回傳 False。
    """
    program = _text(step, "open_program", enable_logging)
    if program is None:
        return False
    _log(enable_logging, "info", f"Open program: {program}")

    redirects = _redirects(step, enable_logging)
    if redirects is None:
        return False

    # A program opened under this name by an earlier run is still registered: starting another
    # one would leave the first without a name to close it by.
    # 先前的執行以同名開啟的程式仍在註冊中：再開一個會讓第一個失去可用來關閉它的名稱。
    if name in process_manager_instance.process_dict:
        _log(enable_logging, "error", f"A program named {name} is already open")
        return False

    # Registered only once it runs, so a program that could not start does not keep its name.
    # 成功啟動後才註冊，無法啟動的程式不會佔用名稱。
    execute_process = ExecuteProcess(**redirects, environment=step_environment(step))
    execute_process.start_process(program)
    process_manager_instance.process_dict[name] = execute_process
    return True


def close_program(step: Mapping[str, object], enable_logging: bool = False) -> bool:
    """
    Close a program using process_manager_instance.
    使用 process_manager_instance 關閉程式。

    Args:
        step (dict): Dictionary containing 'close_program'.
                     包含 'close_program' 的字典。
        enable_logging (bool): Whether to enable logging. 是否啟用日誌紀錄。

    Returns:
        bool: True if success, False otherwise, also when no open program has this name.
              成功回傳 True，失敗回傳 False；沒有以此名稱開啟的程式時也回傳 False。
    """
    program = _text(step, "close_program", enable_logging)
    if program is None:
        return False
    _log(enable_logging, "info", f"Close program: {program}")
    if not process_manager_instance.close_process(program):
        _log(enable_logging, "error", f"No open program is named {program}")
        return False
    return True
