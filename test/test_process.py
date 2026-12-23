"""Tests for test_pioneer.process modules"""
import subprocess  # nosec B404  # only its constants are used
from unittest.mock import MagicMock, patch

import psutil
import pytest

from test_pioneer.process.execute_process import ExecuteProcess, kill_process_tree
from test_pioneer.process.process_manager import ProcessManager


class TestExecuteProcess:
    def test_init_defaults(self):
        ep = ExecuteProcess()
        assert ep.process is None
        # Not PIPE: nothing reads it, so a program would hang once it is full.
        assert ep.redirect_stdout == subprocess.DEVNULL
        assert ep.redirect_stderr == subprocess.DEVNULL

    @patch("test_pioneer.process.execute_process.subprocess.Popen")
    def test_start_process_discards_output_by_default(self, mock_popen):
        ep = ExecuteProcess()
        ep.start_process("echo hello")
        assert mock_popen.call_args.kwargs["stdout"] == subprocess.DEVNULL
        assert mock_popen.call_args.kwargs["shell"] is False
        assert ep.process is not None

    @patch("test_pioneer.process.execute_process.subprocess.Popen")
    def test_start_process_with_file_redirect(self, mock_popen, tmp_path):
        stdout_path = str(tmp_path / "out.log")
        stderr_path = str(tmp_path / "err.log")
        ep = ExecuteProcess(redirect_stdout=stdout_path, redirect_stderr=stderr_path)
        ep.start_process("echo hello")
        stdout, stderr = mock_popen.call_args.kwargs["stdout"], mock_popen.call_args.kwargs["stderr"]
        assert [stdout.name, stderr.name] == [stdout_path, stderr_path]
        ep._close_files()
        assert stdout.closed

    @patch("test_pioneer.process.execute_process.subprocess.Popen", side_effect=FileNotFoundError("no such program"))
    def test_a_program_that_cannot_start_leaves_no_file_open(self, mock_popen, tmp_path):
        ep = ExecuteProcess(redirect_stdout=str(tmp_path / "out.log"))
        with pytest.raises(FileNotFoundError):
            ep.start_process("absent")
        assert mock_popen.call_args.kwargs["stdout"].closed
        assert ep.process is None

    def test_exit_program_no_process(self):
        ep = ExecuteProcess()
        ep.exit_program()  # Should not raise

    @patch("test_pioneer.process.execute_process.psutil.Process")
    def test_exit_program_kills_tree(self, mock_psutil):
        ep = ExecuteProcess()
        ep.process = MagicMock()
        ep.process.pid = 12345

        mock_child = MagicMock()
        mock_psutil.return_value.children.return_value = [mock_child]

        with patch("test_pioneer.process.execute_process.psutil.wait_procs"):
            ep.exit_program()
        mock_child.kill.assert_called_once()
        mock_psutil.return_value.kill.assert_called_once()


    @patch("test_pioneer.process.execute_process.psutil.wait_procs")
    @patch("test_pioneer.process.execute_process.psutil.Process", side_effect=psutil.NoSuchProcess(1))
    def test_killing_a_process_that_has_ended_is_not_an_error(self, mock_process, mock_wait):
        kill_process_tree(1)
        mock_process.assert_called_once_with(1)
        mock_wait.assert_not_called()


class TestProcessManager:
    def test_close_process_existing(self):
        pm = ProcessManager()
        mock_ep = MagicMock()
        pm.process_dict["test"] = mock_ep
        pm.name_set.add("test")

        assert pm.close_process("test") is True
        mock_ep.exit_program.assert_called_once()
        assert "test" not in pm.process_dict
        assert "test" not in pm.name_set

    def test_close_process_nonexistent(self):
        pm = ProcessManager()
        assert pm.close_process("nonexistent") is False

    def test_only_the_programs_opened_since_are_closed(self):
        pm = ProcessManager()
        old, reopened, new = MagicMock(), MagicMock(), MagicMock()
        pm.process_dict.update(old=old, again=MagicMock())
        before = dict(pm.process_dict)
        pm.process_dict.update(again=reopened, new=new)
        assert pm.close_opened_since(before) == ["again", "new"]
        assert pm.process_dict == {"old": old}
        old.exit_program.assert_not_called()
