"""The starter project that ``create_template_dir`` writes: a workflow that runs as it is, and its script."""
import json

SCRIPT_NAME = "sample_files.json"

_WORKFLOW = """\
# yaml-language-server: $schema=https://raw.githubusercontent.com/Integration-Automation/TestPioneer/main/schema/testpioneer.schema.json
#
# Run it from the project directory:
#   python -m test_pioneer validate {parent}/{parent}.yml
#   python -m test_pioneer run {parent}/{parent}.yml
# Every path is relative to the directory TestPioneer is started in.

# Log of the steps
pioneer_log: "test_pioneer.log"

jobs:
  steps:
    # Run one JSON action file with one runner. This one creates {parent}/output/hello.txt.
    # As a sub-process (isolated), a failed action fails the step although this runner writes no report.
    - name: sample_files
      run: {parent}/{script}
      with: file-runner
      isolated: true

    # Pause for a number of seconds.
    - name: short_pause
      wait: 1

    # Examples to copy. Remove the leading "# " and name your own files.
    #
    # - name: api_test
    #   run: tests/api_test.json
    #   with: api-runner            # or web-runner, load-runner, file-runner,
    #                               # gui-runner (pip install test_pioneer[gui])
    #
    # - name: every_script_in_a_folder
    #   run_folder: tests/regression
    #   with: web-runner
    #
    # - name: start_server
    #   open_program: "python -m http.server 8765 --bind 127.0.0.1"
    #   redirect_stdout: "server_out.log"
    #   redirect_stderr: "server_err.log"
    #
    # - name: server_is_up
    #   wait_for:
    #     url: http://127.0.0.1:8765/     # or port: 8765, or file: path/to/file
    #   timeout: 30
    #
    # - name: several_at_once
    #   parallel_run:
    #     runners: ["api-runner", "load-runner"]
    #     scripts: ["tests/api_test.json", "tests/load_test.json"]
    #
    # - name: stop_server
    #   close_program: start_server
    #   always_run: true            # also when a step before it failed
"""


def workflow_template(parent_name: str) -> str:
    """Return the starter workflow for a project whose files are in ``parent_name``."""
    return _WORKFLOW.format(parent=parent_name, script=SCRIPT_NAME)


def script_template(parent_name: str) -> str:
    """Return the action file that the starter workflow runs with the file runner."""
    output = f"{parent_name}/output"
    actions = [
        ["FA_create_dir", {"dir_path": output}],
        ["FA_create_file", {"file_path": f"{output}/hello.txt", "content": "created by file-runner"}],
    ]
    return json.dumps(actions, indent=2) + "\n"
