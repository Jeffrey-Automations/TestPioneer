Getting Started
===============

Features
--------

- **Multi-type testing** -- GUI, Web, API, and Load/Stress testing via pluggable runners
- **YAML configuration** -- Human-readable test workflows, easy to maintain and version control
- **Workflow validation** -- Check a workflow against a versioned JSON Schema and lint rules before anything runs
- **Parallel execution** -- Run multiple test scripts concurrently with different runners
- **Run artifacts** -- Every run has an ID; the output, exit code and files of each runner that fails are kept
- **One report** -- The results of every runner are merged into a single JSON and HTML report, with optional JUnit XML and Markdown
- **Video recording** -- Built-in test session recording for debugging (requires GUI extras)
- **Flow control** -- Time limits for a step or the whole workflow, waiting until a service is ready, and steps that run even after a failure
- **Process management** -- Launch/terminate external programs with stdout/stderr redirection
- **Cross-platform** -- Windows, macOS, and Linux (Python 3.11+)

Requirements
------------

- Python 3.11 or higher

Installation
------------

Install the base package:

.. code-block:: bash

   pip install test_pioneer

Until version 1.0 this brings the web, API, load and file runners. From then on a plain
installation will hold only the engine, so name what you use, which already works:

.. code-block:: bash

   pip install "test_pioneer[all]"        # web, api, load and file
   pip install "test_pioneer[web,api]"    # only the ones you use
   pip install "test_pioneer[all,gui]"    # GUI automation and screen recording too

Quick Start
-----------

One complete example: a workflow that starts a small web site, tests it with the API runner,
then runs an API script and a load test in parallel. It needs only ``pip install "test_pioneer[all]"``;
no browser and no external service.

1. Project Layout
^^^^^^^^^^^^^^^^^

.. code-block:: text

   my_project/
   ├── tests/
   │   ├── test.yaml          # the workflow
   │   ├── api_smoke.json     # API runner script
   │   ├── api_pages.json     # API runner script
   │   └── load_home.json     # load runner script
   └── site/
       └── index.html         # the page the example serves and tests

Create the folders and the page.

.. code-block:: bash

   mkdir tests
   mkdir site
   echo "<html><body>hello</body></html>" > site/index.html

2. Runner Scripts
^^^^^^^^^^^^^^^^^

A runner script is a JSON list of actions. Each one ends by writing its runner's report.

``tests/api_smoke.json``

.. code-block:: json

   [
     ["AT_test_api_method", {"http_method": "get", "test_url": "http://127.0.0.1:8765/site/index.html",
                             "result_check_dict": {"status_code": 200}}],
     ["AT_generate_json_report", {"json_file_name": "api_smoke"}]
   ]

``tests/api_pages.json`` requests a page that does not exist, on purpose, to show what a failure
looks like.

.. code-block:: json

   [
     ["AT_test_api_method", {"http_method": "get", "test_url": "http://127.0.0.1:8765/site/index.html",
                             "result_check_dict": {"status_code": 200}}],
     ["AT_test_api_method", {"http_method": "get", "test_url": "http://127.0.0.1:8765/site/missing.html",
                             "result_check_dict": {"status_code": 200}}],
     ["AT_generate_json_report", {"json_file_name": "api_pages"}]
   ]

``tests/load_home.json``

.. code-block:: json

   [
     ["LD_start_test", {"user_detail_dict": {"user": "fast_http_user"},
                        "user_count": 5, "spawn_rate": 5, "test_time": 3,
                        "tasks": {"get": {"request_url": "http://127.0.0.1:8765/site/index.html"}}}],
     ["LD_generate_json_report", {"json_file_name": "load_home"}]
   ]

3. The Workflow
^^^^^^^^^^^^^^^

``tests/test.yaml``

.. code-block:: yaml

   pioneer_log: "test_pioneer.log"
   jobs:
     steps:
       - name: start_site
         open_program: "python -m http.server 8765 --bind 127.0.0.1"
         redirect_stdout: "site_out.log"
         redirect_stderr: "site_err.log"

       - name: wait_for_site
         wait_for:
           url: http://127.0.0.1:8765/site/index.html
         timeout: 30

       - name: api_smoke
         run: tests/api_smoke.json
         with: api-runner

       - name: api_and_load
         parallel_run:
           runners: ["api-runner", "load-runner"]
           scripts: ["tests/api_pages.json", "tests/load_home.json"]

       - name: stop_site
         close_program: start_site
         always_run: true

Steps run in order. ``run`` executes one script with one runner; ``wait_for`` waits until the site
answers, and ``parallel_run`` starts one process per script and waits for all of them. A failed step
stops the run, but ``always_run`` steps still run, so the site is always closed. A report with a relative name goes into the run's
artifact directory, where TestPioneer reads it; for a file that a runner writes somewhere else, add
``artifacts: ["path/to/file"]`` to the step. Every path is relative to the directory you start
TestPioneer in. :doc:`yaml-configuration` and :doc:`step-types` describe every key.

4. Validate
^^^^^^^^^^^

.. code-block:: bash

   python -m test_pioneer validate tests/test.yaml

.. code-block:: text

   Checked 1 file(s): 0 error(s), 0 warning(s)

Nothing is executed. The YAML syntax, the workflow JSON Schema and the lint rules are checked,
and each problem is reported with its line and column, for example:

.. code-block:: text

   tests/test.yaml:16:13: error: jobs.steps[2].with: 'api-runer' is not one of: gui-runner, web-runner, api-runner, load-runner, file-runner. Did you mean 'api-runner'? [schema-enum]

The command exits with status 1 on an error. See :doc:`validation`.

5. Run Locally
^^^^^^^^^^^^^^

.. code-block:: bash

   python -m test_pioneer run tests/test.yaml

.. code-block:: text

   Run 20261008T041404Z-1c9e7a52 failed: 3 runner execution(s) (2 passed, 1 failed); artifacts: artifacts/20261008T041404Z-1c9e7a52; 99 recorded test(s), 1 not passed
   Report: report/testpioneer-report.json
   Report: report/testpioneer-report.html

The run failed, and the command exited with status 1, because ``api_pages.json`` recorded a
failed request. (The number of recorded tests changes from run to run: it includes every request
of the load test.) Open ``report/testpioneer-report.html`` to see which one. Then create the page
and run again:

.. code-block:: bash

   echo "<html><body>found</body></html>" > site/missing.html
   python -m test_pioneer run tests/test.yaml

.. code-block:: text

   Run 20261008T041429Z-427f5a29 passed: 3 runner execution(s) (3 passed); 99 recorded test(s), 0 not passed
   Report: report/testpioneer-report.json
   Report: report/testpioneer-report.html

``python -m test_pioneer -e tests/test.yaml`` executes the same workflow and writes the same
files, but always exits with status 0, as it did in earlier versions. In Python:

.. code-block:: python

   from test_pioneer import execute_yaml

   result = execute_yaml("tests/test.yaml")
   print(result.status.value, result.summary())

A YAML string can be executed directly:

.. code-block:: python

   yaml_content = """
   jobs:
     steps:
       - name: my_test
         run: tests/api_smoke.json
         with: api-runner
   """
   execute_yaml(yaml_content, yaml_type="String")

6. Where the Output Goes
^^^^^^^^^^^^^^^^^^^^^^^^

.. list-table::
   :header-rows: 1
   :widths: 34 22 44

   * - Path
     - Written
     - Content
   * - ``report/testpioneer-report.html``
     - Every run
     - One page for the whole run: steps, each runner execution, the tests it recorded, links to
       its artifacts.
   * - ``report/testpioneer-report.json``
     - Every run
     - The same result for programs. ``--report_formats json,html,junit`` adds
       ``report/testpioneer-junit.xml``.
   * - ``artifacts/<run-id>/runners/<runner>/<nn>-<step>/``
     - A runner that did not pass
     - ``stdout.log``, ``stderr.log``, the runner's own report, and ``collected/`` with the files
       named under ``artifacts:``.
   * - ``artifacts/<run-id>/testpioneer/``
     - A run that did not pass
     - ``execution.log`` (what TestPioneer did) and ``manifest.json`` (the result).
   * - ``test_pioneer.log``
     - When ``pioneer_log`` is set
     - Step log.
   * - ``site_out.log``, ``site_err.log``
     - When ``redirect_stdout`` / ``redirect_stderr`` are set
     - Output of the program started by ``open_program``.

A run that passed leaves nothing under ``artifacts/``. ``--keep_artifacts always``, or
``keep_artifacts: always`` in the workflow, keeps everything; ``artifacts_path`` and
``report_path`` move the two folders. See :doc:`artifacts` and :doc:`reports`.

7. Run in CI
^^^^^^^^^^^^

.. code-block:: yaml

   name: tests
   on: [push, pull_request]
   jobs:
     test:
       runs-on: ubuntu-latest
       steps:
         - uses: actions/checkout@v7
         - uses: actions/setup-python@v7
           with:
             python-version: "3.12"
         - run: pip install "test_pioneer[all]"
         - name: Validate the workflow
           run: python -m test_pioneer validate tests/test.yaml
         - name: Run the workflow
           run: python -m test_pioneer run tests/test.yaml --report_formats json,html,junit
         - name: Keep the report and the artifacts
           if: always()
           uses: actions/upload-artifact@v7
           with:
             name: testpioneer
             path: |
               report/
               artifacts/

``validate`` fails the job in seconds when the workflow is wrong, ``run`` fails it when a test
fails, and the upload step keeps the report either way.

8. Open the Workflow in an Editor
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

`PyBreeze <https://github.com/Jeffrey-Automations/PyBreeze>`_ is the visual editor of this
tool family. Any editor with a YAML language server completes keys and runner names from the
schema when the workflow starts with this line:

.. code-block:: yaml

   # yaml-language-server: $schema=https://raw.githubusercontent.com/Integration-Automation/TestPioneer/main/schema/testpioneer.schema.json

An editor can also check text that is not saved yet: ``python -m test_pioneer validate --format
json -`` reads the workflow from standard input and prints its problems with line and column
(:doc:`validation`).

A starter project, whose workflow runs as it is, is created in ``.TestPioneer`` with:

.. code-block:: bash

   python -m test_pioneer init

One command can run several workflows, one after the other:

.. code-block:: bash

   python -m test_pioneer run tests/api.yaml tests/web.yaml
   python -m test_pioneer run --dry_run tests/api.yaml tests/web.yaml   # only list the steps

- The reports of each go to a folder of its own, ``report/api/`` and ``report/web/`` here, and a ``--run_id`` gets
  ``-1``, ``-2`` and so on added.
- A workflow that fails, or that cannot be read, does not keep the ones after it from running. The
  command exits with status 1 when one of them did not pass.
- ``--tags`` and the other options apply to every file. A file in which no step has the tag is an error.
- ``--dry_run`` shows the steps after ``include``, ``tags`` and ``matrix`` are applied, with expressions as they
  are written: it needs no variable and shows no value.

With the GitHub Action of this repository, three steps are enough. It installs TestPioneer, validates
the workflows, runs them and shows the summary on the page of the job:

.. code-block:: yaml

   steps:
     - uses: actions/checkout@v7
     - uses: actions/setup-python@v7
       with:
         python-version: "3.12"
     - uses: Integration-Automation/TestPioneer@main    # better: a tag or a commit
       with:
         workflows: tests/*.yaml
         extras: web,api
         args: --tags smoke

To check workflows before each commit with `pre-commit <https://pre-commit.com>`_:

.. code-block:: yaml

   repos:
     - repo: https://github.com/Integration-Automation/TestPioneer
       rev: main                                        # better: a tag or a commit
       hooks:
         - id: testpioneer-validate
           files: ^tests/.*\.yaml$                      # which files are workflows

9. Troubleshooting
^^^^^^^^^^^^^^^^^^

.. list-table::
   :header-rows: 1
   :widths: 40 60

   * - What you see
     - Cause and fix
   * - ``validate`` reports ``missing-file``
     - Script paths are relative to the directory you run from. Run from the project root, or
       pass ``--base_dir``.
   * - The run is ``failed`` although every runner exited normally
     - A runner recorded a failed test in its report. The HTML report lists it; the raw file is
       under ``artifacts/<run-id>/runners/``.
   * - Warning ``artifact pattern ... matched no file written by this runner``
     - The script did not write the file that the step names under ``artifacts:``: its last action
       is not a ``*_generate_json_report``, the path is a different one, or (web and GUI runners)
       recording was not switched on with ``WR_set_record_enable`` / ``AC_set_record_enable``.
   * - A failed test does not fail the CI job
     - The job uses ``-e``, which always exits with status 0. Use ``run``.
   * - A runner is reported as not installed
     - Install the extra that the message names, such as ``pip install test_pioneer[gui]``.
   * - ``start_site`` fails, or the API tests cannot connect
     - ``python`` is not on the ``PATH`` (use ``python3`` or a full path in ``open_program``), or
       port 8765 is taken.

Upgrading from an earlier version? See :doc:`migration`.
