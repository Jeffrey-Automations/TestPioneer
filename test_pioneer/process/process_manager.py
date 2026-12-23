"""The programs that ``open_program`` steps started, by step name."""
from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from test_pioneer.process.execute_process import ExecuteProcess


class ProcessManager:
    """
    Manage multiple ExecuteProcess instances.
    管理多個 ExecuteProcess 實例。
    """

    def __init__(self) -> None:
        # Set of process names
        # 儲存程序名稱的集合
        self.name_set: set[str] = set()

        # Dictionary mapping process name to ExecuteProcess instance
        # 將程序名稱映射到 ExecuteProcess 實例的字典
        self.process_dict: dict[str, ExecuteProcess] = {}

    def close_process(self, job_name: str) -> bool:
        """
        Close a process by its job name.
        根據程序名稱關閉對應的子程序。

        Args:
            job_name (str): The name of the process to close.
                            要關閉的程序名稱。

        Returns:
            bool: False when no open program has this name.
                  沒有以此名稱開啟的程式時回傳 False。
        """
        execute_process = self.process_dict.pop(job_name, None)
        if execute_process is None:
            return False
        self.name_set.discard(job_name)
        execute_process.exit_program()
        return True

    def close_opened_since(self, earlier: Mapping[str, ExecuteProcess]) -> list[str]:
        """
        Close every program that is not in ``earlier`` and return their names.
        關閉所有不在 ``earlier`` 中的程式，並回傳它們的名稱。

        Args:
            earlier (Mapping[str, ExecuteProcess]): A copy of ``process_dict`` taken before.
                                                    先前取得的 ``process_dict`` 副本。
        """
        names = [name for name, process in self.process_dict.items() if earlier.get(name) is not process]
        for name in names:
            self.close_process(name)
        return names


# Global instance of ProcessManager
# 全域的 ProcessManager 實例
process_manager_instance = ProcessManager()
