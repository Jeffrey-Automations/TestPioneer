Changelog
=========

Unreleased
----------

- A failed action of a ``run`` or ``run_folder`` step fails the run. It used to be noticed only when the
  script wrote a report (:doc:`migration`)
- One extra per runner: ``web``, ``api``, ``load``, ``file``, ``gui``, and ``all`` for the first four. From version
  1.0 on, an installation without extras will bring no runner (:doc:`runners`)
- A step imports only the runner it uses, and names the extra to install when its package is missing
- An ``artifacts`` pattern with a drive letter is refused on every system
- Time limits: ``timeout`` for a step and for the whole workflow (:doc:`step-types`)
- ``wait_for`` waits until a URL, a port or a file is ready
- ``continue_on_error`` and ``always_run`` decide what a failed step does to the ones after it
- ``retry`` tries a failed step again; one that passes then is marked as flaky (:doc:`step-types`)
- ``outputs`` hands values to later steps, as ``${{ steps.STEP.OUTPUT }}`` (:doc:`variables`)
- ``matrix`` runs a step once for each combination of variables (:doc:`step-types`)
- ``python -m test_pioneer run`` takes several workflow files, and ``--dry_run`` lists the steps without
  running them (:doc:`getting-started`)
- ``python -m test_pioneer compare`` shows new failures, flaky tests and slower steps since the runs before
  (:doc:`reports`)
- An API test has the same name in the report whether it passed or failed: ``GET http://...``. A failed one
  used to have the method as the script writes it, such as ``get``
- A GitHub Action and a pre-commit hook (:doc:`getting-started`)
- File arguments of the command line can be patterns such as ``tests/*.yaml`` on every system
- ``python -m test_pioneer init`` creates the starter project
- ``isolated: true`` runs the runner of a ``run`` or ``run_folder`` step as a sub-process, so its
  exit status counts
- Variables: ``${{ env.NAME }}``, with an optional default, and ``env`` for a step or the whole workflow
  (:doc:`variables`)
- Secrets: ``${{ secrets.NAME }}``, masked in logs, reports and artifacts, as every ``password`` is
- ``include`` takes the steps of another workflow file (:doc:`step-types`)
- ``tags`` on a step, with ``--tags`` and ``--skip_tags`` for ``python -m test_pioneer run`` and in ``RunOptions``
- ``max_parallel`` limits how many scripts of a ``parallel_run`` step run at the same time
- A new HTML report: the outcome in a sentence, a time strip of the steps, what failed and why, then every
  step and runner; for light and dark, small screens and the keyboard (:doc:`reports`)
- Report format ``markdown``: a short summary for a CI job page (:doc:`reports`)
- Installed packages can add runners (:doc:`runners`)
- The workflow schema is version 1.4.0, the result format version 1.1 (``attempts``, ``flaky``, ``retried``)
- A program started by ``open_program`` no longer hangs once it has printed more than a pipe holds
- ``python -m test_pioneer run`` closes the programs its workflow left open
  (``RunOptions(close_programs=True)`` in Python)
- ``close_program`` fails when no open program has the name it gives
- A program that could not be started no longer keeps its step name
- The password of an encrypted archive now reaches ``unzip_zipfile`` as the bytes it needs
- An unusable ``executor_path`` fails the ``parallel_run`` step instead of raising ``TypeError``
- Interrupting ``parallel_run`` also stops what its runners started, such as a browser
- ``create_template_dir`` writes a starter workflow that runs as it is
- Minimum versions for the runner packages (:doc:`artifacts`)

v0.1.38 to v0.1.43
------------------

- Python 3.11 is the lowest supported version (0.1.42)
- Workflow validation without execution: ``python -m test_pioneer validate``, a versioned JSON
  Schema (``schema/testpioneer.schema.json``) and lint rules, with diagnostics located by line
  and column (:doc:`validation`)
- Every run has an ID and returns a result; the output, exit code and files of each runner that
  did not pass are kept under ``artifacts/<run-id>/`` (:doc:`artifacts`)
- Runner reports are read, a failed test in one fails the run, and one consolidated JSON and HTML
  report is written per run, with optional JUnit XML (:doc:`reports`)
- ``python -m test_pioneer run`` exits with status 1 when the run did not pass
- New optional workflow keys: ``artifacts_path``, ``keep_artifacts``, ``report_path``,
  ``report_formats``, and ``artifacts`` on ``run``, ``run_folder`` and ``parallel_run``
- Existing workflows and ``python -m test_pioneer -e`` behave as before (:doc:`migration`)

v0.1.33
-------

- Current stable release
- YAML-driven test execution with pluggable runners
- Parallel execution support
- Video recording for GUI tests
- Docker images for GUI and non-GUI testing
- GitHub Actions CI pipeline
