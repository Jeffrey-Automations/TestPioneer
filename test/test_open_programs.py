"""Programs opened by a workflow, as real processes: their output and what happens to them at the end."""
import json
import sys
import time
from pathlib import Path

import psutil
import pytest

from test_pioneer import RunOptions, execute_yaml
from test_pioneer.cli import main
from test_pioneer.models.result import Status
from test_pioneer.process.process_manager import process_manager_instance

# More than any platform's pipe buffer, then a sign that the program got past its output.
NOISY = """
import pathlib, sys, time
sys.stdout.write("x" * 400_000)
sys.stdout.flush()
pathlib.Path("got_past_its_output").touch()
time.sleep(60)
"""
QUIET = "import os, pathlib, time\npathlib.Path('pid').write_text(str(os.getpid()))\ntime.sleep(60)\n"
NO_REPORT = RunOptions(report_formats=[])


@pytest.fixture(autouse=True)
def close_what_a_test_leaves_open():
    """Stop the programs a test did not close, also when it fails."""
    yield
    process_manager_instance.close_opened_since({})


def _workflow(program: str, *steps: dict) -> str:
    """Return a workflow that opens ``program`` as ``server`` and then runs ``steps``."""
    Path("program.py").write_text(program, encoding="utf-8")
    server = {"name": "server", "open_program": f"{Path(sys.executable).as_posix()} program.py"}
    return json.dumps({"jobs": {"steps": [server, *steps]}})


def _wait_until(path: str, seconds: int = 20) -> bool:
    """Wait for a file the program writes; the time limit only matters when the test fails."""
    process = process_manager_instance.process_dict["server"].process
    for _ in range(seconds * 10):
        if Path(path).is_file() and (path != "pid" or Path(path).read_text(encoding="utf-8")):
            return True
        if process.poll() is not None:
            return False
        time.sleep(0.1)
    return False


def test_a_program_whose_output_is_not_redirected_does_not_hang():
    assert execute_yaml(_workflow(NOISY), "String", NO_REPORT).status is Status.PASSED
    assert _wait_until("got_past_its_output")


def test_by_default_a_program_stays_open_for_a_later_run():
    execute_yaml(_workflow(QUIET), "String", NO_REPORT)
    process = process_manager_instance.process_dict["server"].process
    assert process.poll() is None
    closing = json.dumps({"jobs": {"steps": [{"name": "stop", "close_program": "server"}]}})
    assert execute_yaml(closing, "String", NO_REPORT).status is Status.PASSED
    assert not psutil.pid_exists(process.pid) or process.poll() is not None


def test_close_programs_stops_what_a_stopped_run_left_open():
    workflow = _workflow(QUIET, {"name": "broken", "run": "absent.json", "with": "file-runner"},
                         {"name": "stop", "close_program": "server"})
    options = RunOptions(run_id="r1", report_formats=[], close_programs=True)
    result = execute_yaml(workflow, "String", options)
    assert [step.status for step in result.steps] == [Status.PASSED, Status.ERROR, Status.CANCELLED]
    assert process_manager_instance.process_dict == {}
    log = Path("artifacts/r1/testpioneer/execution.log").read_text(encoding="utf-8")
    assert "Program 'server' was still open and has been closed" in log


def test_the_run_command_closes_the_programs_of_its_workflow():
    Path("flow.yml").write_text(_workflow(QUIET), encoding="utf-8")
    assert main(["run", "flow.yml", "--report_formats", "none"]) == 0
    assert process_manager_instance.process_dict == {}


def test_closing_a_name_that_was_never_opened_fails_the_step():
    result = execute_yaml(json.dumps({"jobs": {"steps": [{"name": "stop", "close_program": "sevrer"}]}}),
                          "String", NO_REPORT)
    assert result.status is Status.FAILED
    assert result.steps[0].message == "No open program is named sevrer"
