Consolidated Report
===================

Each runner has its own report format. TestPioneer reads them, translates them into one result
model and writes a single report for the whole run, whatever runners took part.

Report Files
------------

.. list-table::
   :header-rows: 1
   :widths: 35 12 53

   * - File
     - Format
     - Purpose
   * - ``report/testpioneer-report.json``
     - ``json``
     - The canonical, machine-readable result of the run.
   * - ``report/testpioneer-report.html``
     - ``html``
     - The same data for people: one self-contained page with the steps, every runner execution,
       its recorded tests and links to its artifacts.
   * - ``report/testpioneer-junit.xml``
     - ``junit``
     - JUnit XML for CI systems that display test results. Not written by default.
   * - ``report/testpioneer-summary.md``
     - ``markdown``
     - A short summary for a job page or a comment: the steps and what did not pass. Not written by
       default.

``json`` and ``html`` are written after every run, into ``report`` below the working directory,
and replace the files of the previous run. Change this in the workflow:

.. code-block:: yaml

   report_path: "build/report"            # default: report
   report_formats: [json, html, junit]    # default: [json, html]; [] writes no report
   jobs:
     steps:
       - name: run_api_test
         run: tests/api_test.json
         with: api-runner

or for one run, which takes precedence over the workflow:

.. code-block:: bash

   python -m test_pioneer run tests/test.yaml --report_path build/report --report_formats json,html,junit
   python -m test_pioneer run tests/test.yaml --report_formats none

.. code-block:: python

   from test_pioneer import RunOptions, execute_yaml

   result = execute_yaml("tests/test.yaml", options=RunOptions(report_formats=["junit"]))
   print(result.reports)

A report that cannot be written never changes the outcome of the run; the problem is added to
``warnings`` in the result.

Getting a Runner's Report into the Run
--------------------------------------

A runner's report is read from the artifact directory of its execution (:doc:`artifacts`). A
script ends in its runner's report action, and a report with a relative name is written there:

.. code-block:: json

   [
     ["AT_test_api_method", {"http_method": "get", "test_url": "http://localhost:8080/users",
                             "result_check_dict": {"status_code": 200}}],
     ["AT_generate_json_report", {"json_file_name": "api_users"}]
   ]

Nothing else is needed. A file that a runner writes somewhere else, such as a screenshot or a
report with an absolute name, is declared by the step with ``artifacts:``, and TestPioneer copies
it into the artifact directory when the runner ends:

.. code-block:: yaml

   jobs:
     steps:
       - name: run_api_test
         run: tests/api_test.json
         with: api-runner
         artifacts:
           - reports/api_*.json
           - screenshots

       - name: parallel_tests
         parallel_run:
           runners: ["web-runner", "api-runner"]
           scripts: ["tests/web.json", "tests/api.json"]
           artifacts:
             - ["reports/web_*.json", "screenshots"]
             - ["reports/par_api_*.json"]

Rules of ``artifacts``:

- A pattern is relative to the working directory and may use ``*``, ``?`` and ``**``. A folder
  stands for every file below it.
- For ``parallel_run`` it is a list with one list of patterns per script, in the same order.
- Only files changed since the runner started are copied, so a report left by an earlier run is
  never taken for this one.
- The files are copied, not moved, to ``collected/`` in the runner's artifact directory, with
  their relative path.
- A pattern that is absolute or contains ``..`` is not used. That, a pattern that matches no new
  file and a file that cannot be copied each add a warning to the result.

A workflow written for earlier runner versions may still declare the reports themselves. That
does no harm: a pattern that the runner satisfied inside its own artifact directory is not
reported as unmatched.

Reading a Runner's Report
-------------------------

The web, API, load and GUI runners write a pair of files, ``<name>_success.json`` and
``<name>_failure.json``. Every record in them becomes one **recorded test** of the runner
execution:

.. list-table::
   :header-rows: 1
   :widths: 22 30 48

   * - Runner
     - Report action
     - A test is named by
   * - ``api-runner``
     - ``AT_generate_json_report``
     - The HTTP method and the URL.
   * - ``web-runner``
     - ``WR_generate_json_report``
     - The function that was called. Recording must be on: ``WR_set_record_enable``.
   * - ``gui-runner``
     - ``AC_generate_json_report``
     - The function that was called. Recording must be on: ``AC_set_record_enable``.
   * - ``load-runner``
     - ``LD_generate_json_report``
     - The HTTP method and the request name.
   * - ``file-runner``
     - None
     - FileAutomation writes no report, so only its outcome and output are known.

The parameters of web and GUI actions are left out of the test name, because they can hold text
that was typed, such as a password. The value of a secret that the workflow uses is masked everywhere
in the report (:doc:`variables`).

A script whose action fails makes its runner execution ``failed`` without a report too: with the exit
status of a sub-process, or with the message ``1 action(s) failed`` for a ``run`` or ``run_folder`` step
that calls the runner inside the TestPioneer process. A runner execution whose report holds a
failed test is ``failed`` as well, with the message ``1 of 3 recorded test(s) failed``, and so are its
step and the run.

A report that is not valid JSON, does not have the expected layout, or is larger than 50 MB is
not read. The runner keeps the status it had, a warning is added, and the file stays in the
artifact directory.

A runner package keeps one list of records per process, and its report writes the whole list.
``run`` and ``run_folder`` steps call the runner inside the TestPioneer process, so the report
file of a later step of the same runner also holds the records of the earlier ones. TestPioneer
counts each record once, for the step that produced it: a report that starts with the records
already counted adds only what follows them. A failure is therefore blamed on the step it
happened in, and not on the later ones. If a script clears its runner's records, the next report
does not start with the earlier records and all of it counts. The raw report file is kept as the
runner wrote it. The entries of a ``parallel_run`` step are separate processes, so each of their
reports holds only its own records.

JSON Report
-----------

``testpioneer-report.json`` is the result described in :doc:`artifacts`, with the recorded tests
of each runner execution in ``cases``:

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

``summary`` counts runner executions and the top-level ``cases`` counts recorded tests.
``report`` is the raw runner report the cases came from, relative to ``artifact_dir`` of the
run; it is ``null`` when the runner's files were not kept. An execution with ``retried`` was run again
(``retry``, :doc:`step-types`) and is in no count. The steps, timing fields and the rest
are as in the manifest, which holds the same data.

HTML Report
-----------

``testpioneer-report.html`` answers the questions about a run in the order they come up:

1. **Did it pass?** The outcome and one or two sentences: how many steps and recorded tests did not
   pass, what did not run, and what passed only on a later attempt.
2. **Where did it break, and what took the time?** A strip with one part per step, as wide as the
   step took long. A part leads to its step.
3. **What failed, and why?** Every failed test and step with its message, up to ten tests per runner.
   A link leads to the runner that recorded it.
4. **Everything else.** All steps, then one section per runner execution with its recorded tests and
   its kept artifacts, the raw runner report among them. The section of a runner that passed is
   closed. A test that was recorded many times, as in a load test, is one row with its number.

"Show only what did not pass" leaves out the steps and runners that passed; a flaky step stays.

The page follows the light or dark setting of the system, fits a phone, can be used with the keyboard
and can be printed. Every status has a word and a sign, not only a colour.

It is a single file with no script and no external resource, so it can be attached to a CI
run or mailed as it is. The artifact links are relative to the page: keep ``report/`` and
``artifacts/`` side by side, or upload both, for them to work. Every name and message that comes
from a workflow or a runner is escaped.

Markdown Summary
----------------

GitHub Actions shows Markdown on the page of a job when it is added to the file that
``GITHUB_STEP_SUMMARY`` names:

.. code-block:: yaml

   - name: Run the workflow
     run: python -m test_pioneer run tests/test.yaml --report_formats json,html,markdown
   - name: Show the summary
     if: always()
     run: cat report/testpioneer-summary.md >> "$GITHUB_STEP_SUMMARY"

It lists every step and the first 50 failed tests, with their messages shortened.

JUnit XML
---------

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Element
     - Content
   * - ``<testsuite>``
     - One per runner execution, named ``<runner>: <script>``. ``timestamp`` is its start in UTC,
       to the second and without a zone suffix.
   * - ``<testcase>``
     - One per recorded test. A runner execution without a report is a single test named after
       its script.
   * - ``workflow steps`` suite
     - The steps that are not runner steps (``wait``, ``download_file``, ...), so a failed
       download is not lost.
   * - ``<failure>``, ``<error>``, ``<skipped>``
     - Status ``failed``, ``error`` and ``cancelled``.

Compatibility
-------------

- ``report/`` is new output of every run. Set ``report_formats: []`` to write nothing.
- ``artifacts`` is a new, optional step key; a workflow without it runs as before.
- A run can now be ``failed`` where it used to pass unnoticed: when a collected runner report
  holds a failed test. ``python -m test_pioneer -e`` still exits with status 0 either way.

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

It reads JSON reports and manifests, in any order, and sorts them by the time their runs started. A
report is replaced by the next run, so copy it somewhere first; or set ``keep_artifacts: always`` and
compare ``artifacts/*/testpioneer/manifest.json``. In CI, download the reports of earlier jobs.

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
       (``retry``, :doc:`step-types`).
   * - Slower steps
     - Took more than 1.5 times as long as the median of the runs before, and at least a second longer.

``--format markdown`` is for a CI job page and ``--format json`` for other tools. ``--fail_on_new`` exits with
status 1 when there is a new failure, so a pipeline can tolerate the known ones. In Python,
``compare_reports(paths)`` returns the same as a list of ``Comparison`` objects, one per workflow.
