Step Settings
=============

What a step can be told besides its action: what a failure means, how long it may take, how often it
is tried, in which variants it runs and in which runs it takes part.

.. list-table::
   :header-rows: 1
   :widths: 25 30 45

   * - Setting
     - Steps that take it
     - Effect
   * - ``continue_on_error``
     - All
     - ``true``: the steps after it run although it failed. :ref:`failed-steps`
   * - ``always_run``
     - All
     - ``true``: it runs although an earlier step failed. :ref:`failed-steps`
   * - ``retry``
     - All
     - How often it is tried again. :ref:`retry`
   * - ``tags``
     - All
     - Labels to select steps by. :ref:`tags`
   * - ``timeout``
     - ``run``, ``run_folder``, ``parallel_run``, ``wait_for``
     - Seconds it may take. :ref:`time-limits`
   * - ``matrix``
     - ``run``, ``run_folder``, ``parallel_run``, ``wait_for``, ``download_file``, ``unzip_zipfile``
     - Runs it once per combination of values. :ref:`matrix`
   * - ``outputs``
     - The same
     - Hands values to later steps. :ref:`outputs`
   * - ``env``
     - ``run``, ``run_folder``, ``parallel_run``, ``open_program``, ``include``
     - Environment variables. :doc:`variables`
   * - ``isolated``
     - ``run``, ``run_folder``
     - ``true``: the runner is a process of its own. :ref:`isolated`

.. _failed-steps:

Failed Steps
------------

A step that fails stops the run: the steps after it are recorded as ``cancelled``. Two settings
change that:

.. code-block:: yaml

   jobs:
     steps:
       - name: start_server
         open_program: python server.py

       - name: optional_data
         download_file: https://example.com/data.zip
         file_path: data.zip
         continue_on_error: true       # go on without it

       - name: api_test
         run: tests/api_test.json
         with: api-runner

       - name: stop_server
         close_program: start_server
         always_run: true              # clean up in any case

``always_run`` also works when the workflow has timed out.

Neither changes the result: a step that failed still fails the run and the exit status of
``python -m test_pioneer run``. An exception, for example from a program that does not exist, is raised
once the ``always_run`` steps are done; with ``continue_on_error`` it is only recorded.

A *test* that fails is different from a *step* that fails. A runner that ran to its end and reported
failed tests makes the run ``failed``, but the steps after it run.

.. _retry:

Trying Again
------------

``retry`` says how often a step is tried again after it, or one of its tests, failed:

.. code-block:: yaml

   - name: checkout
     run: tests/checkout.json
     with: web-runner
     retry: 2                # three attempts at most

- The last attempt is the result of the step. The ones before it stay in the report, marked as tried
  again, and are not counted; the JUnit report leaves them out.
- A step that passes after a failed attempt is **flaky**. The run passes, but the summary line and the
  reports name the step, its message says why it failed before, and the artifacts of the failed
  attempts are kept as those of a failed run are.
- ``timeout`` applies to each attempt. Once the ``timeout`` of the workflow has passed, no further
  attempt starts.
- What an attempt changed, for example in a database, is still changed for the next one.

.. _time-limits:

Time Limits
-----------

``timeout`` is a whole number of seconds. On a step it limits that step, at the top level of the
workflow all of them together:

.. code-block:: yaml

   timeout: 1800
   jobs:
     steps:
       - name: api_test
         run: tests/api_test.json
         with: api-runner
         timeout: 120

- A runner that is still running when the time is up is stopped, with everything it started, and is
  recorded as an ``error``. What it wrote until then is kept.
- A ``run``, ``run_folder`` or ``wait_for`` step that timed out has failed, so it stops the run. A
  ``parallel_run`` step does not, as with any other failure of its runners.
- When the time of the workflow is up, the step in progress is stopped and the ones after it do not
  run, except those with ``always_run``. The limit of the workflow does not apply to those: give one
  that could hang a ``timeout`` of its own.
- ``open_url``, ``download_file`` and ``unzip_zipfile`` cannot be interrupted. The limit of the workflow
  is checked when they are done.

.. _matrix:

Several Variants of a Step
--------------------------

``matrix`` runs a step once for each combination of the values it lists:

.. code-block:: yaml

   - name: web_test
     run: tests/${{ env.BROWSER }}.json
     with: web-runner
     matrix:
       BROWSER: [chrome, firefox]
       WIDTH: [360, 1920]

This makes four steps, ``web_test (chrome, 360)``, ``web_test (chrome, 1920)`` and so on, which run one
after the other and are reported one by one. The variables are environment variables of the step, as
those of ``env`` are: its texts, its ``env`` and the runner can use them.

- Every other setting applies to each combination. As for any step, one that fails stops the ones
  after it; with ``continue_on_error: true`` the other combinations run.
- The values are texts, numbers, ``true`` or ``false``, without expressions. There can be 256
  combinations at most.
- A step with a matrix cannot have ``outputs``.

.. _tags:

Running Only Some Steps
-----------------------

``tags`` labels a step, so that a run can be limited to some steps or leave some out:

.. code-block:: yaml

   jobs:
     steps:
       - name: start_server
         open_program: python server.py

       - name: api_smoke
         run: tests/api_smoke.json
         with: api-runner
         tags: [smoke, api]

       - name: load_test
         run: tests/load.json
         with: load-runner
         tags: [slow]

       - name: stop_server
         close_program: start_server
         always_run: true

.. code-block:: bash

   python -m test_pioneer run tests/test.yaml --tags smoke         # without load_test
   python -m test_pioneer run tests/test.yaml --skip_tags slow     # the same here

- A step without tags always runs, as preparation and cleanup should.
- With ``--tags``, a step with tags runs when it has at least one of them. With ``--skip_tags``, a step
  that has one of them does not run, whatever ``--tags`` says.
- A step that is left out is not part of the result; the execution log names it. Its variables and
  secrets are not needed.
- A tag that no step has is an error, so a typing mistake does not pass as a run without tests.

``--dry_run`` shows which steps are left (:doc:`command-line`). In Python:
``RunOptions(tags=["smoke"], skip_tags=["slow"])``.

.. _isolated:

Isolated Runners
----------------

A ``run`` or ``run_folder`` step calls its runner inside the TestPioneer process. That is fast, and the
steps share what the runner keeps, such as an open browser. With ``isolated: true`` the runner is a
process of its own, as in ``parallel_run``:

.. code-block:: yaml

   - name: prepare_files
     run: tests/prepare_files.json
     with: file-runner
     isolated: true

- Nothing of the runner's state reaches the next step, and a crash of the runner does not end
  TestPioneer.
- Only a process can be stopped, so a step with a time limit, its own or the workflow's, always runs
  this way.
- The scripts of an isolated ``run_folder`` step are one runner execution each; inside the process the
  folder is one.
- A failed action makes the run ``failed`` either way.
