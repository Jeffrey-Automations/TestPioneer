"""Which packages are installed, and what to tell a user about one that is not."""
from __future__ import annotations

import importlib.util
import sys
from collections.abc import Mapping

# The extra of TestPioneer that installs a runner package. ``all`` holds every one but ``gui``.
EXTRAS: Mapping[str, str] = {
    "je_web_runner": "web",
    "je_api_testka": "api",
    "je_load_density": "load",
    "automation_file": "file",
    "je_auto_control": "gui",
}


def is_installed(package_name: str) -> bool:
    """
    Check if a given package is installed.
    檢查指定套件是否已安裝。

    Args:
        package_name (str): The name of the package to check.
                            要檢查的套件名稱。

    Returns:
        bool: True if the package is installed, False otherwise.
              若套件已安裝回傳 True，否則回傳 False。
    """
    if package_name in sys.modules:
        return sys.modules[package_name] is not None
    return importlib.util.find_spec(package_name) is not None


def not_installed(needed_by: str, package_name: str) -> str:
    """
    Say that ``needed_by`` cannot run without a package, and which extra installs it.
    說明 ``needed_by`` 缺少哪個套件而無法執行，以及要安裝哪個額外依賴。
    """
    extra = EXTRAS.get(package_name)
    hint = f" Install it with: pip install test_pioneer[{extra}]" if extra else ""
    return f"'{needed_by}' needs the '{package_name}' package, which is not installed here.{hint}"
