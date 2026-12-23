Runners
=======

A runner executes the scripts of one kind of test. Each is a package of its own, with its own actions
and its own documentation; TestPioneer starts it, watches it and reads its report.

.. list-table::
   :header-rows: 1
   :widths: 17 14 24 45

   * - Runner
     - Extra
     - Project
     - For
   * - ``api-runner``
     - ``api``
     - `APITestka <https://github.com/Jeffrey-Automations/APITestka>`_
     - Requests to REST APIs, with checks of the answer
   * - ``web-runner``
     - ``web``
     - `WebRunner <https://github.com/Jeffrey-Automations/WebRunner>`_
     - Web pages in a browser, with Selenium
   * - ``load-runner``
     - ``load``
     - `LoadDensity <https://github.com/Jeffrey-Automations/LoadDensity>`_
     - Load and stress tests
   * - ``file-runner``
     - ``file``
     - `FileAutomation <https://github.com/Jeffrey-Automations/FileAutomation>`_
     - Files, archives and cloud storage (``FA_*`` actions)
   * - ``gui-runner``
     - ``gui``
     - `AutoControlGUI <https://github.com/Jeffrey-Automations/AutoControlGUI>`_
     - Desktop programs, by mouse, keyboard and image. Needs a display

:doc:`installation` says how to install them.

A step names its runner with ``with``, a ``parallel_run`` step one per script:

.. code-block:: yaml

   - name: web_test
     run: tests/web_test.json
     with: web-runner

   - name: parallel_tests
     parallel_run:
       runners: ["web-runner", "api-runner"]
       scripts: ["tests/web.json", "tests/api.json"]

When a Runner Has Failed
------------------------

An execution of a runner is ``failed`` when an action of its script failed, or when its report holds a
failed test. The script needs no report for the first; with one, the report of the run says which test
it was (:doc:`reports`).

.. _runner-plugins:

Runners from Other Packages
---------------------------

An installed package can add a runner. TestPioneer finds it by an entry point: the name is the one for
``with``, the value an object that describes the runner. In the ``pyproject.toml`` of the package:

.. code-block:: toml

   [project.entry-points."test_pioneer.runners"]
   db-runner = "my_db_runner.test_pioneer_plugin:RUNNER"

and in ``my_db_runner/test_pioneer_plugin.py``:

.. code-block:: python

   from test_pioneer.runner.adapter import ModuleRunner

   RUNNER = ModuleRunner("db-runner", "my_db_runner")

TestPioneer then runs ``python -m my_db_runner --execute_file <script>`` for a step with
``with: db-runner``. What the package has to do:

- Exit with 0 when the script passed and with another status when it did not.
- Write its files into the directory that ``TEST_PIONEER_ARTIFACT_DIR`` names, when that is set
  (:ref:`runner-contract`).
- To have its tests in the report, pass ``report=`` a reader: an object whose ``read(directory)`` returns
  a ``test_pioneer.report.readers.ParsedReport``, or ``None`` when there is no report. For the two-file
  format of the built-in runners use ``RecordPairReader`` from the same module.

Such a runner is always a process of its own, also in ``run`` and ``run_folder`` steps. ``validate`` and
``python -m test_pioneer schema`` know it where the package is installed; the published schema lists only
the built-in runners. A runner that cannot be loaded, or that uses the name of another one, is left out
with a message on the console, or in the ``pioneer_log`` file when there is one.
