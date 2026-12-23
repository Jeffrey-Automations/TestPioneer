YAML Configuration
==================

TestPioneer uses YAML files to define test workflows. Each YAML file describes a
sequence of steps to execute.

File Structure
--------------

.. code-block:: yaml

   pioneer_log: "test_pioneer.log"       # Optional: log file path
   recording_path: "test_video"          # Optional: video recording output (requires GUI extras)
   artifacts_path: "artifacts"           # Optional: where a run keeps its artifacts
   keep_artifacts: on_failure            # Optional: on_failure, always or never
   report_path: "report"                 # Optional: where the consolidated report is written
   report_formats: [json, html]          # Optional: json, html, junit, markdown; [] for none
   timeout: 1800                         # Optional: seconds the whole workflow may take
   env:                                  # Optional: environment variables of what it starts
     BASE_URL: http://127.0.0.1:8080
   jobs:
     steps:
       - name: step_name
         # ... step configuration

Top-Level Keys
--------------

.. list-table::
   :header-rows: 1
   :widths: 20 15 65

   * - Key
     - Required
     - Description
   * - ``pioneer_log``
     - No
     - Path to the log file. When set, all step execution logs are written to this file.
   * - ``recording_path``
     - No
     - Path for video recording output (without extension). Requires ``test_pioneer[gui]``.
   * - ``artifacts_path``
     - No
     - Directory that receives ``<run-id>/`` with the artifacts of a run. Defaults to
       ``artifacts``. See :doc:`artifacts`.
   * - ``keep_artifacts``
     - No
     - ``on_failure`` (default) keeps the artifacts of what did not pass, ``always`` keeps
       everything, ``never`` keeps nothing.
   * - ``report_path``
     - No
     - Directory of the consolidated report. Defaults to ``report``. See :doc:`reports`.
   * - ``report_formats``
     - No
     - List out of ``json``, ``html``, ``junit`` and ``markdown``. Defaults to ``[json, html]``; an empty list
       writes no report.
   * - ``timeout``
     - No
     - Seconds the whole workflow may take. No limit by default. See :doc:`step-types`, "Time
       Limits".
   * - ``env``
     - No
     - Environment variables for every runner and program the workflow starts. See :doc:`variables`.
   * - ``jobs``
     - Yes
     - Container for the ``steps`` list.

Steps
-----

Each step must have a unique ``name`` key. The step type is determined by which action
key is present (``run``, ``wait``, ``open_url``, etc.).

.. code-block:: yaml

   jobs:
     steps:
       - name: run_api_test
         run: tests/api_test.json
         with: api-runner

       - name: wait_for_service
         wait_for:
           url: http://127.0.0.1:8080/health
         timeout: 30

       - name: run_web_test
         run: tests/web_test.json
         with: web-runner

       - name: open_docs
         open_url: https://example.com
         url_open_method: open_new_tab

       - name: launch_app
         open_program: path/to/program
         redirect_stdout: output.log
         redirect_stderr: errors.log

       - name: parallel_tests
         parallel_run:
           runners: ["web-runner", "api-runner"]
           scripts: ["./tests/web.json", "./tests/api.json"]

Rules
-----

- Every step **must** have a ``name`` that no other step of the same workflow has.
- Duplicate step names cause execution to abort.
- Steps are executed sequentially in the order they appear, except for
  ``parallel_run`` which launches sub-processes concurrently.
- An ``include`` step stands for the steps of another file, and ``tags`` select which steps run. See
  :doc:`step-types`.
- If any step fails, the steps after it do not run, except those with ``always_run: true``. A step
  with ``continue_on_error: true`` does not stop the ones after it, and one with ``retry`` is tried again
  first. See :doc:`step-types`.

These rules, the key names and the value types can be checked without executing the
workflow: see :doc:`validation`.

Full Example
------------

.. code-block:: yaml

   pioneer_log: "test_pioneer.log"
   recording_path: "test_video"
   jobs:
     steps:
       # Run an API test
       - name: run_api_test
         run: tests/api_test.json
         with: api-runner

       # Wait 5 seconds
       - name: short_pause
         wait: 5

       # Wait until a service answers, for 60 seconds at most
       - name: wait_for_service
         wait_for:
           url: http://127.0.0.1:8080/health

       # Run a web test
       - name: run_web_test
         run: tests/web_test.json
         with: web-runner

       # Open a URL in the browser
       - name: open_docs
         open_url: https://example.com
         url_open_method: open_new_tab

       # Launch an external program
       - name: launch_app
         open_program: path/to/program
         redirect_stdout: output.log
         redirect_stderr: errors.log

       # Run tests in parallel
       - name: parallel_tests
         parallel_run:
           runners: ["web-runner", "api-runner"]
           scripts: ["./tests/web.json", "./tests/api.json"]

       # Run all JSON files in a folder
       - name: run_all_in_folder
         run_folder: tests/regression/
         with: web-runner

       # Download a file
       - name: download_asset
         download_file: https://example.com/asset.zip
         file_path: ./downloads/asset.zip

       # Unzip
       - name: extract_asset
         unzip_zipfile: true
         zip_file_path: ./downloads/asset.zip
         extract_path: ./assets/

       # Close the program launched earlier, also when a step in between failed
       - name: close_launched_app
         close_program: launch_app
         always_run: true
