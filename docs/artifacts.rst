Runs and Artifacts
==================

Every execution of a workflow is a **run** with an ID. TestPioneer collects what each runner printed, how
it ended and which files it wrote. When the run ends, that is kept for what did not pass.

.. code-block:: text

   artifacts/
     <run-id>/
       runners/
         api-runner/
           01-api_test/              one directory per runner execution
             stdout.log
             stderr.log
             collected/              files the step named under artifacts
             ...                     files the runner wrote itself
         web-runner/
           02-parallel_tests-1/      script 1 of a parallel_run step
       testpioneer/
         execution.log               what TestPioneer did
         manifest.json               the result of the run

A directory is named after the position of the execution in the run and its step. Characters that are not
safe in a path are replaced, so a step name can never point outside the run.

What Is Kept
------------

.. list-table::
   :header-rows: 1
   :widths: 22 78

   * - ``keep_artifacts``
     - Result
   * - ``on_failure``
     - The default. A run that passed leaves nothing behind. One that did not pass, or has a flaky step,
       keeps ``testpioneer/`` and the directory of every runner execution that did not pass.
   * - ``always``
     - Every run keeps everything.
   * - ``never``
     - Nothing is kept, even when the run fails.

Set it, and the location, in the workflow or for one run:

.. code-block:: yaml

   artifacts_path: build/artifacts
   keep_artifacts: always

.. code-block:: bash

   python -m test_pioneer run tests/test.yaml --artifacts_path build/artifacts --keep_artifacts always

A problem with the artifacts never changes the outcome of the run; it is added to ``warnings`` in the
result.

Run ID
------

An ID such as ``20261008T031542Z-9f2c1a7b`` is the start time in UTC and a random suffix. You can choose
one instead, of 1 to 64 letters, digits, ``.``, ``_`` or ``-``, that starts with a letter or digit and does
not end with ``.``:

.. code-block:: bash

   python -m test_pioneer run tests/test.yaml --run_id nightly-42

The directory ``<artifacts_path>/<run-id>/`` is claimed before the first step. If it exists already, the
run stops there and changes nothing, and of two runs that start with the same ID at the same time only one
gets it. A run removes only the directory it has claimed itself.

.. _run-result:

The Result
----------

``execute_yaml`` returns the result of the run, and ``manifest.json`` and the JSON report hold the same
data:

.. code-block:: json

   {
     "format_version": "1.1",
     "run_id": "20261008T031542Z-9f2c1a7b",
     "status": "failed",
     "started_at": "2026-10-08T03:15:42.105Z",
     "finished_at": "2026-10-08T03:15:49.871Z",
     "duration_ms": 7766,
     "workflow": "tests/test.yaml",
     "message": null,
     "artifact_dir": "artifacts/20261008T031542Z-9f2c1a7b",
     "summary": {"passed": 1, "failed": 1, "error": 0, "cancelled": 0, "total": 2},
     "steps": [
       {
         "name": "parallel_tests",
         "action": "parallel_run",
         "status": "failed",
         "started_at": "2026-10-08T03:15:42.110Z",
         "finished_at": "2026-10-08T03:15:49.870Z",
         "duration_ms": 7760,
         "message": "Runner api-runner (tests/api.json) failed: exit code 1",
         "attempts": 1,
         "flaky": false
       }
     ],
     "runners": [
       {
         "runner": "api-runner",
         "script": "tests/api.json",
         "step": "parallel_tests",
         "status": "failed",
         "exit_code": 1,
         "started_at": "2026-10-08T03:15:42.131Z",
         "finished_at": "2026-10-08T03:15:49.870Z",
         "duration_ms": 7739,
         "message": "exit code 1",
         "artifact_dir": "runners/api-runner/02-parallel_tests-2",
         "report": null,
         "retried": false,
         "artifacts": [
           {"path": "runners/api-runner/02-parallel_tests-2/stderr.log", "kind": "log", "size": 412}
         ]
       }
     ],
     "warnings": []
   }

- ``summary`` counts runner executions. The recorded tests, ``cases``, and ``reports`` are described in
  :doc:`reports`.
- Paths inside ``runners`` are relative to ``artifact_dir``. ``kind`` is ``log``, ``report``,
  ``screenshot``, ``video``, ``trace`` or ``other``, by file extension.
- ``exit_code`` is ``null`` for a runner that was called inside the TestPioneer process.

.. list-table::
   :header-rows: 1
   :widths: 15 85

   * - Status
     - Meaning
   * - ``passed``
     - Finished without a problem.
   * - ``failed``
     - Ran to the end and reported a failure: an action or a recorded test failed, a process exited with a
       non-zero status, or a step did not do its work.
   * - ``error``
     - Could not be completed: a script or runner that does not exist, a process that could not be started,
       a time limit, an exception.
   * - ``cancelled``
     - Did not run because an earlier step stopped the run, or was interrupted.

A step takes the worst status of itself and its runner executions, and the run the worst status of its
steps: ``error`` over ``failed`` over ``cancelled`` over ``passed``.

.. _runner-contract:

What a Runner Is Given
----------------------

Each runner execution receives two environment variables:

.. list-table::
   :header-rows: 1
   :widths: 35 65

   * - Variable
     - Value
   * - ``TEST_PIONEER_RUN_ID``
     - The ID of the run.
   * - ``TEST_PIONEER_ARTIFACT_DIR``
     - Absolute path of the directory this execution may write into. It exists before the runner starts.

Its working directory stays the one TestPioneer was started in. A runner supports this natively when it
does two things:

1. With ``TEST_PIONEER_ARTIFACT_DIR`` set, it writes a report with a relative name below that directory and
   creates missing folders there. An absolute name is used as it is.
2. ``python -m <package> --execute_file <script>`` exits with a non-zero status when an action of the script
   failed or a failure was recorded, and with 0 otherwise.

The five runner packages do both from the lowest versions that TestPioneer installs: ``je_web_runner``
0.0.94, ``je_api_testka`` 0.0.148, ``je_load_density`` 0.0.79, ``automation_file`` 0.0.54 and
``je_auto_control`` 0.0.229. FileAutomation writes no report, so only the exit status applies to it.

For any runner, native or not, TestPioneer records the output, the exit status and the times, and collects
the files that the step names under ``artifacts`` (:ref:`collecting-files`).
