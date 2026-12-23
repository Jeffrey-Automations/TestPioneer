"""Start external programs and stop them together with everything they started."""
import os
import shlex
import subprocess
import sys
from collections.abc import Mapping
from typing import IO, List, Optional, Union

import psutil

# How long a killed process may take to disappear before it is given up on.
_KILL_WAIT_SECONDS = 5


def kill_process_tree(pid: int) -> None:
    """
    Kill a process and all its children, and wait until they are gone.
    終止程序與其所有子程序，並等待它們結束。

    Args:
        pid (int): Process ID of the parent. A process that has already ended is ignored.
                   父程序的 ID；已結束的程序會被忽略。
    """
    try:
        parent = psutil.Process(pid)
        processes = [*parent.children(recursive=True), parent]
    except psutil.NoSuchProcess:
        return
    for process in processes:
        try:
            process.kill()
        except psutil.NoSuchProcess:
            continue
    psutil.wait_procs(processes, timeout=_KILL_WAIT_SECONDS)


class ExecuteProcess:
    """
    A class to start and manage external processes.
    用來啟動並管理外部子程序的類別。
    """

    def __init__(
        self,
        redirect_stdout: Union[str, int] = subprocess.DEVNULL,
        redirect_stderr: Union[str, int] = subprocess.DEVNULL,
        environment: Optional[Mapping[str, str]] = None,
    ):
        """
        Output that is not redirected is discarded. It must not go to a pipe that nobody reads: the
        program would stop at its next write once the pipe is full.
        未重定向的輸出會被捨棄。不能送進沒有人讀取的 pipe，否則 pipe 滿了之後程式會停在下一次寫入。

        Args:
            redirect_stdout (Union[str, int]): Path to stdout file or a subprocess constant.
                                               標準輸出重定向檔案路徑或 subprocess 常數。
            redirect_stderr (Union[str, int]): Path to stderr file or a subprocess constant.
                                               標準錯誤輸出重定向檔案路徑或 subprocess 常數。
            environment (Mapping[str, str], optional): Variables added to the environment of the program.
                                                       加入程式環境的變數。
        """
        super().__init__()
        self.process: Optional[subprocess.Popen[bytes]] = None
        self.redirect_stdout: Union[str, int] = redirect_stdout
        self.redirect_stderr: Union[str, int] = redirect_stderr
        self.environment: Mapping[str, str] = environment or {}
        self._files: List[IO[str]] = []

    def _target(self, redirect: Union[str, int]) -> Union[IO[str], int]:
        """Return what Popen writes to: the opened file of a path, or the constant itself."""
        if not isinstance(redirect, str):
            return redirect
        # Closed by _close_files: when the start fails, or when the program is stopped.
        file = open(redirect, "w", encoding="utf-8")  # pylint: disable=consider-using-with
        self._files.append(file)
        return file

    def _close_files(self) -> None:
        for file in self._files:
            file.close()
        self._files = []

    def start_process(self, shell_command: Union[str, List[str]]) -> None:
        """
        Start a subprocess with given command. Raises ``OSError`` when it cannot be started.
        使用指定的命令啟動子程序。無法啟動時拋出 ``OSError``。

        Args:
            shell_command (Union[str, List[str]]): Command to execute as string or argument list.
                                                   要執行的命令字串或參數列表。
        """
        # Always pass argument list to subprocess; never use shell=True (command injection risk).
        # On Windows, split with posix=False to preserve backslash paths.
        if isinstance(shell_command, list):
            args = shell_command
        else:
            is_windows = sys.platform in ("win32", "cygwin", "msys")
            args = shlex.split(shell_command, posix=not is_windows)

        try:
            # 建立子程序
            self.process = subprocess.Popen(
                args=args,
                stdout=self._target(self.redirect_stdout),
                stderr=self._target(self.redirect_stderr),
                shell=False,
                env={**os.environ, **self.environment} if self.environment else None,
            )
        except BaseException:
            self._close_files()
            raise

    def exit_program(self) -> None:
        """
        Terminate the process and all its children, then close redirected file handles.
        終止子程序及其所有子程序，並關閉重定向的檔案處理器。
        """
        if not self.process:
            return
        try:
            kill_process_tree(self.process.pid)
        finally:
            self._close_files()
