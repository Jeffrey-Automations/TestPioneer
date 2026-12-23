Upgrading
=========

What changes for a project that already uses TestPioneer. Workflows need no edit: every new key is
optional. Some mistakes that used to pass unnoticed now fail.

In Short
--------

1. Install with extras: ``pip install "test_pioneer[all]"`` (:doc:`installation`).
2. Check the workflows: ``python -m test_pioneer validate <files>``. It finds what used to be ignored, such
   as a misspelled key.
3. In CI, use ``run`` instead of ``-e``, so that a failed run fails the job.
4. Add ``/report/`` and ``/artifacts/`` to ``.gitignore``.
5. End each script with its report action, so that the report names the tests (:doc:`reports`).

From 0.1.44 to 1.0
------------------

**A plain installation brings no runner.** ``pip install test_pioneer`` used to install the API, web, load
and file runners, and ``test_pioneer[gui]`` brought them along too. Name what you use:

.. list-table::
   :header-rows: 1
   :widths: 40 60

   * - Installed until now
     - The same from 1.0 on
   * - ``test_pioneer``
     - ``test_pioneer[all]``
   * - ``test_pioneer[gui]``
     - ``test_pioneer[all,gui]``
   * - ``test_pioneer[all]``, or single extras
     - No change, but only the named runners are installed

Change this wherever a new environment is made: requirements files, CI jobs, Dockerfiles. An environment
that is only upgraded keeps its runners, because pip does not remove them, so a missing extra shows up
later, in the next new one. ``validate`` then warns about ``runner-not-installed``.

Nothing else changes: workflows, reports, the command line and the Python API are those of 0.1.44.

From 0.1.43 to 0.1.44
---------------------

A run that used to pass can fail now
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

- **A failed action fails the run.** A ``run`` or ``run_folder`` step whose script had a failed action, but
  wrote no report, used to be ``passed``. Its runner execution is now ``failed``, and so are the step, the
  run and the exit status of ``python -m test_pioneer run``. The steps after it still run, and ``-e`` still
  exits with status 0. A workflow that starts to fail here was failing before.
- **Closing a program that is not open fails** the ``close_program`` step, and like any failed step it stops
  the run. It used to be reported as passed.
- **A missing runner package fails the step** with the extra to install. A ``run`` step used to raise
  ``ModuleNotFoundError``, and ``parallel_run`` started a process that could not work.

Programs are treated differently
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

- ``python -m test_pioneer run`` **closes the programs its workflow left open**, also after a failed step.
  ``-e`` and ``execute_yaml`` still leave them running.
- **Output of** ``open_program`` **that is not redirected is discarded.** It used to go to a pipe that nothing
  read, and a program that printed more than the pipe holds stopped there.

Text and keys that have a meaning now
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

- ``timeout``, ``env``, ``isolated``, ``continue_on_error``, ``always_run``, ``retry``, ``matrix``, ``outputs``, ``tags``,
  ``wait_for``, ``include`` and, in ``parallel_run``, ``max_parallel`` used to be ignored. A value that cannot be used
  is refused with a ``YamlException`` before any step runs.
- **Text that contains** ``${{`` **is an expression** (:doc:`variables`). One that is not supported, or names a
  variable that is not set, stops the workflow before its first step. ``${NAME}`` and ``$NAME`` are left alone.
- **A password in the workflow is a warning** of ``validate``, so ``validate --strict`` fails for it. Its value is
  masked in logs and reports.

Installation
^^^^^^^^^^^^

- **There is one extra per runner.** A plain installation still brings the runners, until 1.0.
- **The runner packages have a minimum version** (:ref:`runner-contract`): the first releases that exit with a
  non-zero status when an action fails.

Reports
^^^^^^^

- **The HTML report looks different.** It is still one file at the same place. Programs should read the JSON
  report, whose fields are unchanged; ``attempts``, ``flaky`` and ``retried`` are new.
- **A failed API test is named** ``GET http://...``, as one that passed is, and no longer with the method as the
  script writes it.

From 0.1.37 or Earlier to 0.1.43
--------------------------------

New files
^^^^^^^^^

.. list-table::
   :header-rows: 1
   :widths: 30 34 36

   * - Path
     - Written
     - Turn it off or move it
   * - ``report/``
     - After every run, replacing the report before
     - ``report_formats: []``; ``report_path``
   * - ``artifacts/<run-id>/``
     - Only for a run that did not pass
     - ``keep_artifacts: never``; ``artifacts_path``

What behaves differently
^^^^^^^^^^^^^^^^^^^^^^^^

- **Python 3.11** is the lowest supported version.
- ``execute_yaml`` returned ``None`` and now returns a ``RunResult``. It takes the same arguments and raises
  the same exceptions.
- **A run can be failed where it used to end silently**: when a ``parallel_run`` runner exits with a non-zero
  status, and when a runner's report holds a failed test. The exit status of ``-e`` does not change.
- **A download that fails now fails its step**, and the steps after it do not run.
- **Step names are unique per workflow, not per process.** A second ``execute_yaml`` call in the same process
  can reuse the names of the first. ``open_program`` refuses to start another program under a name that is
  still open.
- **Runner processes get two more environment variables**, ``TEST_PIONEER_RUN_ID`` and
  ``TEST_PIONEER_ARTIFACT_DIR``.
- The console output of ``parallel_run`` runners is copied from log files ten times a second, so lines of
  different runners can interleave differently.
- **Interrupting** a ``parallel_run`` step (Ctrl+C) also stops the runner processes it started.
- For a workflow file that is not a mapping, the exception says ``Not a dict: got list`` and no longer
  contains the content of the file.

For Tools That Drive TestPioneer
--------------------------------

``python -m test_pioneer -e <yaml>`` and ``create_template_dir`` work as before. These interfaces are stable
and better to build on:

- ``python -m test_pioneer validate --format json`` and the codes of its problems (:doc:`validation`);
- ``schema/testpioneer.schema.json`` and ``python -m test_pioneer schema``;
- ``python -m test_pioneer run`` with ``--run_id``, ``--report_path`` and ``--report_formats``, its exit status, and the
  JSON report or ``artifacts/<run-id>/testpioneer/manifest.json`` (:doc:`artifacts`, :doc:`reports`).
