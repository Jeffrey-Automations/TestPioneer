"""Execute a workflow: read it, fill in its variables, and run its steps in a session."""
import os
import time
from collections.abc import Callable, Mapping, Sequence
from typing import Protocol

from test_pioneer.artifacts.session import RunOptions, RunSession
from test_pioneer.executor.browser.url import open_url
from test_pioneer.executor.file.file_processing import download_single_file, unzip_zipfile
from test_pioneer.executor.program.external_program import close_program, open_program
from test_pioneer.executor.run.executor_run import run
from test_pioneer.executor.run.executor_run_folder import run_folder
from test_pioneer.executor.run.parallel_run import parallel_run
from test_pioneer.executor.step_flow import StepFlow, check_flow_settings
from test_pioneer.executor.test_recorder.logger import set_logger
from test_pioneer.executor.time.wait import blocked_wait
from test_pioneer.executor.time.wait_for import wait_until_ready
from test_pioneer.executor.workflow_file import WorkflowPlan, plan_workflow
from test_pioneer.logging.loggin_instance import step_log_check, test_pioneer_logger
from test_pioneer.models.result import RunResult
from test_pioneer.process.process_manager import process_manager_instance
from test_pioneer.utils.exception.exceptions import YamlException
from test_pioneer.utils.package.check import is_installed, not_installed
from test_pioneer.variables.expansion import expand_workflow
from test_pioneer.variables.outputs import OutputError, StepOutputs, check_outputs
from test_pioneer.variables.secrets import masked

StepHandler = Callable[[Mapping[str, object], str, bool], bool]


class Recorder(Protocol):
    """What the executor needs of the screen recorder of je_auto_control."""

    def set_recording_flag(self, recording: bool) -> None:
        """Tell the recorder to go on or to stop."""

    def is_alive(self) -> bool:
        """Whether the recorder still writes its video."""


# Step type to handler mapping
# 步驟類型對應的處理函式
_STEP_HANDLERS: Mapping[str, StepHandler] = {
    "run": lambda step, name, enable_logging: run(step=step, enable_logging=enable_logging),
    "run_folder": lambda step, name, enable_logging: run_folder(
        step=step, enable_logging=enable_logging, mode="run_folder"),
    "open_url": lambda step, name, enable_logging: open_url(step=step, enable_logging=enable_logging),
    "download_file": lambda step, name, enable_logging: download_single_file(step=step, enable_logging=enable_logging),
    "wait_for": lambda step, name, enable_logging: wait_until_ready(step=step, enable_logging=enable_logging),
    "wait": lambda step, name, enable_logging: blocked_wait(step=step, enable_logging=enable_logging),
    "open_program": lambda step, name, enable_logging: open_program(
        step=step, name=name, enable_logging=enable_logging),
    "close_program": lambda step, name, enable_logging: close_program(step=step, enable_logging=enable_logging),
    "unzip_zipfile": lambda step, name, enable_logging: unzip_zipfile(step=step, enable_logging=enable_logging),
    "parallel_run": lambda step, name, enable_logging: parallel_run(step=step, enable_logging=enable_logging),
}


def _stop_recorder(recorder: Recorder | None) -> None:
    """Stop the recording thread if active."""
    if recorder is not None:
        recorder.set_recording_flag(False)
        while recorder.is_alive():
            time.sleep(0.1)


def _validate_steps(steps: Sequence[Mapping[str, object]], enable_logging: bool) -> bool:
    """Validate step names for duplicates. Returns True if valid."""
    # Names are unique within one workflow. The names of an earlier execute_yaml call in this
    # process do not count; a program it left open stays in process_dict and can still be closed.
    process_manager_instance.name_set.clear()
    for step in steps:
        name = step.get("name")
        if name is None:
            step_log_check(
                enable_logging=enable_logging, logger=test_pioneer_logger, level="error",
                message="Step need name tag")
            return False
        if name in process_manager_instance.name_set:
            step_log_check(
                enable_logging=enable_logging, logger=test_pioneer_logger, level="error",
                message=f"job name duplicated: {name}")
            return False
        process_manager_instance.name_set.add(str(name))
    return True


def _setup_recorder(yaml_data: Mapping[str, object], session: RunSession) -> Recorder | None:
    """Start the recorder when the workflow asks for one and je_auto_control is available.

    The package is imported for no other workflow: it brings the desktop libraries along, which
    may not load on a machine without a screen.
    """
    if yaml_data.get("recording_path") is None:
        return None
    if not is_installed("je_auto_control"):
        session.log("warning", not_installed("recording_path", "je_auto_control"))
        return None
    try:
        from test_pioneer.executor.test_recorder.video_recoder import set_recorder
        recorder: Recorder | None = set_recorder(yaml_data=yaml_data)[1]
    except ImportError:
        return None
    return recorder


def _extract_steps(yaml_data: Mapping[str, object]) -> list[dict[str, object]]:
    """Validate top-level YAML structure and return the steps list."""
    if "jobs" not in yaml_data:
        raise YamlException("No jobs tag")
    jobs = yaml_data.get("jobs")
    if not isinstance(jobs, dict):
        raise YamlException("jobs not a dict")
    steps: list[dict[str, object]] | None = jobs.get("steps")
    if not steps:
        raise YamlException("Steps tag is empty")
    return steps


def _dispatch_step(step: Mapping[str, object], name: str, enable_logging: bool) -> bool:
    """Run the first matching handler for a step. Returns False to stop execution."""
    for step_type, handler in _STEP_HANDLERS.items():
        if step_type in step:
            return bool(handler(step, name, enable_logging))
    return True


def _run_with_outputs(step: Mapping[str, object], outputs: StepOutputs, enable_logging: bool) -> bool:
    """Run a step with the outputs of the steps before it, then read its own."""
    try:
        filled = outputs.fill(step)
        succeeded = _dispatch_step(filled, str(step.get("name")), enable_logging)
        if succeeded:
            outputs.read(filled)
    except OutputError as error:
        step_log_check(enable_logging=enable_logging, logger=test_pioneer_logger, level="error", message=str(error))
        return False
    return succeeded


def _run_workflow(yaml_data: Mapping[str, object], enable_logging: bool, session: RunSession) -> None:
    try:
        steps = _extract_steps(yaml_data)
        if not _validate_steps(steps, enable_logging):
            session.fail()
            return
        check_flow_settings(steps)
        check_outputs(steps)
        outputs = StepOutputs(time.time(), session.add_secret)
        StepFlow(session, lambda step: _run_with_outputs(step, outputs, enable_logging)).run(steps)
    except Exception as error:
        step_log_check(
            enable_logging=enable_logging, logger=test_pioneer_logger, level="error",
            message=f"Error: {repr(error)}")
        raise


def execute_yaml(stream: str, yaml_type: str = "File", options: RunOptions | None = None) -> RunResult:
    """
    Execute a YAML workflow and return what happened as a normalized run result.
    執行 YAML 流程，並以正規化的執行結果回傳發生了什麼事。

    Args:
        stream (str): Path of a YAML file, or YAML text when yaml_type is "String".
                      YAML 檔案路徑；yaml_type 為 "String" 時則為 YAML 文字。
        yaml_type (str): "File" (default) or "String". "File"（預設）或 "String"。
        options (RunOptions, optional): Run ID, artifact directory and keep policy; each falls back
                                        to the workflow's own setting, then to the default.
                                        執行 ID、artifact 目錄與保留策略；未指定時依序採用流程設定與預設值。

    Returns:
        RunResult: Status, steps and runner executions of this run.
                   此次執行的狀態、步驟與 runner 執行紀錄。
    """
    options = options or RunOptions()
    plan = plan_workflow(stream, yaml_type, options.tags, options.skip_tags)
    # Every variable is filled in before anything runs, so one that is not set stops the run here.
    # 所有變數都在執行前代入，因此未設定的變數會在此處就中止執行。
    expanded = expand_workflow(plan.data, os.environ)
    with masked(expanded.secrets):
        return _execute(WorkflowPlan(expanded.data, plan.left_out), options,
                        workflow=stream if yaml_type == "File" else None)


def _execute(plan: WorkflowPlan, options: RunOptions, workflow: str | None) -> RunResult:
    """Run a workflow whose variables are filled in."""
    yaml_data = plan.data
    enable_logging = set_logger(yaml_data=yaml_data)
    session = RunSession(yaml_data, options, workflow=workflow)
    recorder = None

    try:
        with session:
            for name in plan.left_out:
                session.log("info", f"Step {name!r} is left out by its tags")
            recorder = _setup_recorder(yaml_data, session)
            _run_workflow(yaml_data, enable_logging, session)
    finally:
        _stop_recorder(recorder)
    return session.result
