Getting Started
===============

This page takes one example from an empty folder to a report: a workflow that starts a small web
site, tests it with the API runner, then runs an API script and a load test side by side. It needs
``pip install "test_pioneer[all]"`` (:doc:`installation`), no browser and no external service.

1. Create the Project
---------------------

.. code-block:: text

   my_project/
   ├── tests/
   │   ├── test.yaml          # the workflow
   │   ├── api_smoke.json     # API runner script
   │   ├── api_pages.json     # API runner script
   │   └── load_home.json     # load runner script
   └── site/
       └── index.html         # the page the example serves and tests

.. code-block:: bash

   mkdir tests
   mkdir site
   echo "<html><body>hello</body></html>" > site/index.html

2. Write the Runner Scripts
---------------------------

A runner script is a JSON list of actions. Each one here ends by writing its runner's report, so
that the single tests appear in the report of the run.

``tests/api_smoke.json``

.. code-block:: json

   [
     ["AT_test_api_method", {"http_method": "get", "test_url": "http://127.0.0.1:8765/site/index.html",
                             "result_check_dict": {"status_code": 200}}],
     ["AT_generate_json_report", {"json_file_name": "api_smoke"}]
   ]

``tests/api_pages.json`` asks for a page that does not exist, on purpose, to show what a failure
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

The actions of each runner are described in the documentation of that runner (:doc:`runners`).

3. Write the Workflow
---------------------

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

- Steps run in order. A failed step stops the run, except for steps with ``always_run``, so the site
  is closed in any case.
- ``wait_for`` goes on as soon as the site answers. ``run`` executes one script with one runner;
  ``parallel_run`` starts one process per script and waits for all of them.
- Every path is relative to the directory you start TestPioneer in.

4. Check It
-----------

.. code-block:: bash

   python -m test_pioneer validate tests/test.yaml

.. code-block:: text

   Checked 1 file(s): 0 error(s), 0 warning(s)

Nothing is executed. A mistake is reported with its place and, where there is one, a suggestion:

.. code-block:: text

   tests/test.yaml:16:13: error: jobs.steps[2].with: 'api-runer' is not one of: gui-runner, web-runner, api-runner, load-runner, file-runner. Did you mean 'api-runner'? [schema-enum]

5. Run It
---------

.. code-block:: bash

   python -m test_pioneer run tests/test.yaml

The output of the runners is followed by a summary:

.. code-block:: text

   Run 20261223T093219Z-8afa51e3 failed: 3 runner execution(s) (2 passed, 1 failed); artifacts: artifacts/20261223T093219Z-8afa51e3; 94 recorded test(s), 1 not passed
     api_and_load failed: Runner api-runner (tests/api_pages.json) failed: exit code 1
   Report: report/testpioneer-report.json
   Report: report/testpioneer-report.html

The run failed, as planned, and the command exited with status 1. (The number of recorded tests
differs from run to run: every request of the load test is one.) Open
``report/testpioneer-report.html``:

.. image:: images/report.png
   :alt: The report of the failed run. It says that 1 of 5 steps did not pass, shows the steps by
         time, and names the failed request with its message, 404 File not found.

6. Fix It
---------

Create the page that was missing and run again:

.. code-block:: bash

   echo "<html><body>found</body></html>" > site/missing.html
   python -m test_pioneer run tests/test.yaml

.. code-block:: text

   Run 20261223T093228Z-cfc8246d passed: 3 runner execution(s) (3 passed); 100 recorded test(s), 0 not passed
   Report: report/testpioneer-report.json
   Report: report/testpioneer-report.html

What a Run Leaves Behind
------------------------

.. list-table::
   :header-rows: 1
   :widths: 40 22 38

   * - Path
     - Written
     - Content
   * - ``report/``
     - Every run, replacing the one before
     - The report for people (HTML) and for programs (JSON). See :doc:`reports`.
   * - ``artifacts/<run-id>/runners/<runner>/<nn>-<step>/``
     - For a runner that did not pass
     - Its output, its own report, and the files the step names under ``artifacts``. See
       :doc:`artifacts`.
   * - ``artifacts/<run-id>/testpioneer/``
     - For a run that did not pass
     - ``execution.log``, what TestPioneer did, and ``manifest.json``, the result.
   * - ``test_pioneer.log``
     - When ``pioneer_log`` is set
     - The log of the steps.
   * - ``site_out.log``, ``site_err.log``
     - When ``redirect_stdout`` and ``redirect_stderr`` are set
     - The output of the program that ``open_program`` started.

Add ``/report/`` and ``/artifacts/`` to ``.gitignore``.

Next
----

- :doc:`step-types` lists everything a step can do, :doc:`step-settings` what every step can be told.
- :doc:`continuous-integration` runs the same workflow for every push.
- :doc:`variables` keeps addresses and passwords out of the file.
- :doc:`api-reference` runs a workflow from Python.
