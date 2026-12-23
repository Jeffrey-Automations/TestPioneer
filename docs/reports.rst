Reports
=======

Each runner writes its results in its own way. TestPioneer reads them all and writes one report for the
whole run.

.. list-table::
   :header-rows: 1
   :widths: 14 36 50

   * - Format
     - File in ``report/``
     - For
   * - ``html``
     - ``testpioneer-report.html``
     - People. Written by default.
   * - ``json``
     - ``testpioneer-report.json``
     - Programs, and ``compare``. Written by default.
   * - ``junit``
     - ``testpioneer-junit.xml``
     - CI systems that show test results
   * - ``markdown``
     - ``testpioneer-summary.md``
     - The page of a CI job, or a comment

The files replace those of the run before. Choose the formats and the directory in the workflow:

.. code-block:: yaml

   report_path: build/report
   report_formats: [json, html, junit]      # [] writes no report

or for one run, on the command line or in Python:

.. code-block:: bash

   python -m test_pioneer run tests/test.yaml --report_path build/report --report_formats json,junit
   python -m test_pioneer run tests/test.yaml --report_formats none

.. code-block:: python

   execute_yaml("tests/test.yaml", options=RunOptions(report_formats=["junit"]))

A report that cannot be written never changes the outcome of the run; the problem becomes one of its
``warnings``.

The HTML Report
---------------

.. image:: images/report.png
   :alt: The report of a failed run: the outcome in a sentence, a strip of the steps by time, the
         failed request with its message, and the table of steps.

The page answers the questions about a run in the order they come up:

1. **Did it pass?** The outcome and one or two sentences: how many steps and recorded tests did not
   pass, what did not run, and what passed only on a later attempt.
2. **Where did it break, and what took the time?** A strip with one part per step, as wide as the
   step took long. A part leads to its step.
3. **What failed, and why?** Every failed test and step with its message, up to ten tests per runner.
   A link leads to the runner that recorded it.
4. **Everything else.** All steps, then one section per runner execution with its recorded tests and
   its kept files. The section of a runner that passed is closed. A test that was recorded many times,
   as in a load test, is one row with its number.

"Show only what did not pass" leaves out the steps and runners that passed; a flaky step stays.

The page follows the light or dark setting of the system, fits a phone, can be used with the keyboard
and can be printed. Every status has a word and a sign, not only a colour.

It is a single file with no script and no external resource, so it can be attached to a CI run or mailed
as it is. The links to artifacts are relative to the page: keep ``report/`` and ``artifacts/`` side by
side, or upload both, for them to work.

Getting Single Tests into the Report
------------------------------------

TestPioneer always knows whether a script passed. For the report to list the single tests in it, end the
script with the report action of its runner:

.. code-block:: json

   [
     ["AT_test_api_method", {"http_method": "get", "test_url": "http://localhost:8080/users",
                             "result_check_dict": {"status_code": 200}}],
     ["AT_generate_json_report", {"json_file_name": "api_users"}]
   ]

.. list-table::
   :header-rows: 1
   :widths: 18 32 50

   * - Runner
     - Report action
     - A test is named by
   * - ``api-runner``
     - ``AT_generate_json_report``
     - The HTTP method and the URL
   * - ``load-runner``
     - ``LD_generate_json_report``
     - The HTTP method and the name of the request
   * - ``web-runner``
     - ``WR_generate_json_report``
     - The function that was called. Switch recording on first: ``WR_set_record_enable``
   * - ``gui-runner``
     - ``AC_generate_json_report``
     - The function that was called. Switch recording on first: ``AC_set_record_enable``
   * - ``file-runner``
     - None
     - It writes no report, so only its outcome and output are known

A relative file name is all that is needed: the runner writes the file into its artifact directory, where
TestPioneer reads it. Parameters of web and GUI actions are left out of the names, because they can hold
text that was typed, such as a password.

- A runner execution whose report holds a failed test is ``failed``, with a message such as
  ``1 of 3 recorded test(s) failed``, and so are its step and the run.
- A report that is not valid JSON, has another layout or is larger than 50 MB is not read. The runner
  keeps its status, a warning is added, and the file stays in the artifact directory.
- ``run`` and ``run_folder`` steps call a runner inside one process, and the runner writes everything it
  has recorded there into each report. TestPioneer counts each record once, for the step that made it.

.. _collecting-files:

Collecting Other Files
----------------------

A file that a runner writes somewhere else, such as a screenshot or a report with an absolute name, is
named by the step under ``artifacts``. It is copied into the artifact directory when the runner ends:

.. code-block:: yaml

   - name: api_test
     run: tests/api_test.json
     with: api-runner
     artifacts:
       - reports/api_*.json
       - screenshots

   - name: parallel_tests
     parallel_run:
       runners: ["web-runner", "api-runner"]
       scripts: ["tests/web.json", "tests/api.json"]
       artifacts:                              # one list per script
         - ["reports/web_*.json", "screenshots"]
         - ["reports/par_api_*.json"]

- A pattern is relative to the working directory and may use ``*``, ``?`` and ``**``. A folder stands for
  every file below it.
- Only files changed since the runner started are copied, so a report of an earlier run is never taken
  for this one.
- The copies are in ``collected/`` in the artifact directory of the runner, with their relative path.
- A pattern that is absolute or contains ``..`` is not used. That, a pattern that matches no new file and
  a file that cannot be copied each add a warning to the result.

The JSON Report
---------------

``testpioneer-report.json`` holds the result of the run that :doc:`artifacts` describes, together with
the recorded tests, ``cases``:

.. code-block:: json

   {
     "format_version": "1.1",
     "run_id": "20261008T031542Z-9f2c1a7b",
     "status": "failed",
     "summary": {"passed": 1, "failed": 1, "error": 0, "cancelled": 0, "total": 2},
     "cases": {"passed": 3, "failed": 1, "error": 0, "cancelled": 0, "total": 4},
     "runners": [
       {
         "runner": "api-runner",
         "script": "tests/api.json",
         "step": "parallel_tests",
         "status": "failed",
         "exit_code": 0,
         "message": "1 of 2 recorded test(s) failed",
         "artifact_dir": "runners/api-runner/02-parallel_tests-2",
         "report": "runners/api-runner/02-parallel_tests-2/collected/reports/par_api_failure.json",
         "retried": false,
         "artifacts": [
           {"path": "runners/api-runner/02-parallel_tests-2/collected/reports/par_api_failure.json",
            "kind": "report", "size": 412}
         ],
         "cases": [
           {"name": "POST http://localhost:8080/login", "status": "failed",
            "message": "HTTPError('500 Server Error')"},
           {"name": "GET http://localhost:8080/users", "status": "passed", "message": null}
         ]
       }
     ],
     "warnings": [],
     "reports": ["report/testpioneer-report.json", "report/testpioneer-report.html"]
   }

``summary`` counts runner executions, the top-level ``cases`` recorded tests. ``report`` is the file the
cases came from, relative to the ``artifact_dir`` of the run, or ``null`` when it was not kept. An
execution with ``retried`` was run again (:ref:`retry`) and is in no count.

JUnit XML
---------

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Element
     - Content
   * - ``<testsuite>``
     - One per runner execution, named ``<runner>: <script>``, with its start in UTC as ``timestamp``.
   * - ``<testcase>``
     - One per recorded test. A runner execution without a report is one test, named after its script.
   * - ``workflow steps`` suite
     - The steps that run no script, such as ``download_file``, so that their failure is not lost.
   * - ``<failure>``, ``<error>``, ``<skipped>``
     - Status ``failed``, ``error`` and ``cancelled``.

Markdown Summary
----------------

Every step and the first 50 failed tests, with their messages shortened. GitHub Actions shows it on the
page of the job when it is added to the file that ``GITHUB_STEP_SUMMARY`` names; the GitHub Action of this
project does that for you (:doc:`continuous-integration`).

.. _comparing-runs:

Comparing Runs
--------------

``compare`` shows what changed in the newest run of a workflow since the runs before it:

.. code-block:: bash

   python -m test_pioneer compare history/*.json

.. code-block:: text

   tests/test.yaml: run 20261223T091500Z-5be0c1d2, compared with 6 earlier run(s)
     New failures (1)
       api_test > tests/api.json > GET http://localhost:8080/users: HTTPError('500 Server Error')
     Flaky (1)
       web_test > tests/web.json > click login: failed in 2 of 7 runs
     Slower steps (1)
       load_test: 41.3 s, usually 22.0 s

It takes JSON reports and manifests in any order and sorts them by the time their runs started. The next
run replaces the report, so copy each one to a folder first; or set ``keep_artifacts: always`` and compare
``artifacts/*/testpioneer/manifest.json``. For CI see :ref:`ci-history`.

.. list-table::
   :header-rows: 1
   :widths: 20 80

   * - Section
     - Meaning
   * - New failures
     - Failed now, and did not fail the last time it ran, or never ran before.
   * - Still failing
     - Failed now and the last time it ran.
   * - Fixed
     - Passed now and failed the last time it ran.
   * - Flaky
     - The outcome changed at least twice in the runs given, or the step passed only on a later attempt
       (:ref:`retry`).
   * - Slower steps
     - Took more than 1.5 times as long as the median of the runs before, and at least a second longer.

- A test is recognised by its step, its script and its name. Renaming one of them makes it a new test.
- ``--format markdown`` is for the page of a CI job, ``--format json`` for other tools.
- ``--fail_on_new`` exits with status 1 when there is a new failure, so that a pipeline can tolerate the
  known ones.
- In Python, ``compare_reports(paths)`` returns the same as objects (:doc:`api-reference`).
