Troubleshooting
===============

Start with the report, ``report/testpioneer-report.html``: it names what failed and links to the output of
the runner. ``artifacts/<run-id>/testpioneer/execution.log`` says what TestPioneer did, step by step.

The Workflow Does Not Start
---------------------------

.. list-table::
   :header-rows: 1
   :widths: 40 60

   * - What you see
     - Cause and what to do
   * - ``validate`` warns about ``missing-file``, or a script is not found
     - Paths are relative to the directory you start in, not to the workflow file. Start in the root of
       the project, or give ``validate`` a ``--base_dir``.
   * - A runner is not installed
     - Install the extra that the message names, for example ``pip install "test_pioneer[gui]"``.
   * - A variable or secret is not set
     - Set it in the environment, or give it a default: ``${{ env.PORT || '8080' }}`` (:doc:`variables`).
   * - No step has the tag
     - ``--tags`` or ``--skip_tags`` names a tag that the workflow does not have. ``--dry_run`` shows the steps.
   * - The run directory exists already
     - An earlier run had the same ``--run_id``. Choose another one, or leave the option out.

A Run Fails and You Do Not See Why
----------------------------------

.. list-table::
   :header-rows: 1
   :widths: 40 60

   * - What you see
     - Cause and what to do
   * - Every runner ended normally, but the run is ``failed``
     - A test failed inside a script. The report lists it under "What failed".
   * - The report says ``exit code 1`` or ``1 action(s) failed`` and names no test
     - The script writes no report, so the single tests are not known. End it with its report action
       (:doc:`reports`), or read ``stdout.log`` and ``stderr.log`` of the runner.
   * - A step fails that used to pass
     - Since the version after 0.1.43 a failed action is noticed in every kind of step
       (:doc:`migration`). The script was failing before.
   * - ``artifact pattern ... matched no file written by this runner``
     - The script did not write that file: its report action is missing, the path is another one, or, for
       web and GUI scripts, recording is off (``WR_set_record_enable``, ``AC_set_record_enable``).
   * - A test passes at one time and fails at another
     - ``compare`` shows how often (:ref:`comparing-runs`), ``retry`` keeps it from failing the run
       (:ref:`retry`).

Programs and Time
-----------------

.. list-table::
   :header-rows: 1
   :widths: 40 60

   * - What you see
     - Cause and what to do
   * - Tests cannot connect to a server that was just started
     - ``open_program`` does not wait. Put a ``wait_for`` step after it (:doc:`step-types`).
   * - ``open_program`` fails, or its program ends at once
     - The program is not on the ``PATH`` (``python3`` instead of ``python``, for example), its port is taken, or
       it needs a shell. ``redirect_stderr`` keeps what it says.
   * - ``open_program`` says the program is open already
     - An earlier ``execute_yaml`` call in the same process left it open. Close it with an ``always_run``
       step, or use ``RunOptions(close_programs=True)``.
   * - A run hangs
     - Give the workflow a ``timeout`` (:ref:`time-limits`).

CI
--

.. list-table::
   :header-rows: 1
   :widths: 40 60

   * - What you see
     - Cause and what to do
   * - A test fails, but the job passes
     - The job uses ``-e``, which always exits with status 0. Use ``run``.
   * - The report is not there after a failure
     - The upload step needs ``if: always()``.
   * - The links to artifacts in the report do not work
     - Upload ``artifacts/`` together with ``report/``, side by side.
   * - GUI tests fail with a message about the display
     - The machine has none. See :doc:`continuous-integration`, "GUI Tests".
