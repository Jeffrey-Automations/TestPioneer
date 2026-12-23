Changelog
=========

What changed for the people who use TestPioneer. :doc:`migration` says what to look out for when you
upgrade.

1.0.0
-----

- **An installation without extras brings no runner.** Install ``test_pioneer[all]`` for what
  ``test_pioneer`` brought until now, or only the runners you use (:doc:`migration`)

0.1.44
------

New for workflows (schema 1.4.0)
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

- ``wait_for`` waits until a URL answers, a port is open or a file exists (:doc:`step-types`)
- ``timeout`` for a step and for the whole workflow, ``continue_on_error``, ``always_run`` (:doc:`step-settings`)
- ``retry`` tries a failed step again; one that passes then is marked as flaky (:ref:`retry`)
- ``matrix`` runs a step once for each combination of variables (:ref:`matrix`)
- ``tags``, to run only some steps (:ref:`tags`), and ``include``, to share steps between files
- Variables from the environment, with defaults, and secrets that are masked in logs, reports and artifacts
  (:doc:`variables`)
- ``outputs`` hands values to later steps, as ``${{ steps.STEP.OUTPUT }}`` (:ref:`outputs`)
- ``isolated: true`` runs a runner as a process of its own, ``max_parallel`` limits how many run at a time

New for running
^^^^^^^^^^^^^^^

- A new HTML report: the outcome in a sentence, a time strip of the steps, what failed and why, then every
  step and runner; for light and dark, small screens and the keyboard (:doc:`reports`)
- A Markdown summary for the page of a CI job
- ``compare`` shows new failures, flaky tests and slower steps since the runs before (:ref:`comparing-runs`)
- ``run`` ends with the steps that did not pass and why, such as the extra to install for a missing runner
- ``run`` takes several workflows, ``--tags`` and ``--skip_tags``, and ``--dry_run`` to list the steps; ``init`` creates a
  starter project (:doc:`command-line`)
- A GitHub Action and a pre-commit hook (:doc:`continuous-integration`)
- One extra per runner, and ``all``. From version 1.0 on, an installation without extras will bring no runner
  (:doc:`installation`)
- Installed packages can add runners (:ref:`runner-plugins`)

Fixed
^^^^^

- A failed action of a ``run`` or ``run_folder`` step fails the run, also when the script writes no report
- A program started by ``open_program`` no longer hangs once it has printed more than a pipe holds
- ``python -m test_pioneer run`` closes the programs its workflow left open
- ``close_program`` fails when no open program has the name it gives
- A program that could not be started no longer keeps its step name
- A step whose runner package is missing says which extra to install
- The password of an encrypted archive reaches ``unzip_zipfile`` as the bytes it needs
- An unusable ``executor_path`` fails the ``parallel_run`` step instead of raising ``TypeError``
- Interrupting ``parallel_run`` also stops what its runners started, such as a browser
- An API test has the same name in the report whether it passed or failed
- An ``artifacts`` pattern with a drive letter is refused on every system
- The starter project runs as it is

0.1.38 to 0.1.43
----------------

- Python 3.11 is the lowest supported version (0.1.42)
- ``validate`` checks a workflow without running it, with a published JSON Schema (:doc:`validation`)
- Every run has an ID and returns a result; what the runners that did not pass have left is kept under
  ``artifacts/<run-id>/`` (:doc:`artifacts`)
- One JSON and HTML report per run, made from the reports of the runners, with optional JUnit XML
  (:doc:`reports`)
- ``run`` exits with status 1 when the run did not pass

0.1.33
------

- Workflows in YAML with pluggable runners, parallel execution, screen recording and Docker images
