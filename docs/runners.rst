Runners
=======

TestPioneer uses a pluggable runner architecture. Each runner handles a specific type
of testing by delegating to a specialized package.

Available Runners
-----------------

.. list-table::
   :header-rows: 1
   :widths: 15 25 60

   * - Runner
     - Package
     - Description
   * - ``gui-runner``
     - `AutoControlGUI <https://github.com/Jeffrey-Automations/AutoControlGUI>`_
     - Desktop GUI automation. Requires ``test_pioneer[gui]`` extras.
   * - ``web-runner``
     - `WebRunner <https://github.com/Jeffrey-Automations/WebRunner>`_
     - Web browser automation using Selenium-based workflows.
   * - ``api-runner``
     - `APITestka <https://github.com/Jeffrey-Automations/APITestka>`_
     - REST API testing with JSON-defined request sequences.
   * - ``load-runner``
     - `LoadDensity <https://github.com/Jeffrey-Automations/LoadDensity>`_
     - Load and stress testing.
   * - ``file-runner``
     - `FileAutomation <https://github.com/Jeffrey-Automations/FileAutomation>`_
     - File, archive and cloud-storage actions (``FA_*`` commands).

Usage
-----

Runners are specified with the ``with`` key in ``run`` and ``run_folder`` steps:

.. code-block:: yaml

   - name: my_web_test
     run: tests/web_test.json
     with: web-runner

For parallel execution, runners are specified as a list:

.. code-block:: yaml

   - name: parallel_tests
     parallel_run:
       runners: ["web-runner", "api-runner"]
       scripts: ["./tests/web.json", "./tests/api.json"]

Runners from Other Packages
---------------------------

An installed package can add a runner. TestPioneer finds it by an entry point: the name is the
``with`` tag, the value an object that describes the runner. In the package's ``pyproject.toml``:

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
  (:doc:`artifacts`).
- To have its tests in the consolidated report, pass ``report=`` a reader: an object whose
  ``read(directory)`` returns a ``test_pioneer.report.readers.ParsedReport``, or ``None`` when there is no
  report. For the two-file format of the built-in runners use ``RecordPairReader`` from the same
  module.

Such a runner is always a sub-process, also in ``run`` and ``run_folder`` steps. ``validate`` and
``python -m test_pioneer schema`` know it where the package is installed; the published schema lists
only the built-in runners. A runner that cannot be loaded, or that uses the name of another one,
is left out with a message on the console, or in the ``pioneer_log`` file when there is one.

Installing Runners
------------------

Each runner has an extra that installs its package:

.. list-table::
   :header-rows: 1
   :widths: 20 40 40

   * - Extra
     - Package
     - For
   * - ``web``
     - ``je_web_runner``
     - ``web-runner``
   * - ``api``
     - ``je_api_testka``
     - ``api-runner``
   * - ``load``
     - ``je_load_density``
     - ``load-runner``
   * - ``file``
     - ``automation-file``
     - ``file-runner``, ``download_file`` and ``unzip_zipfile``
   * - ``gui``
     - ``je_auto_control``
     - ``gui-runner`` and ``recording_path``
   * - ``all``
     - All of them but ``je_auto_control``
     - What an installation without extras brings until version 1.0

.. code-block:: bash

   pip install "test_pioneer[web,api]"

A step imports only the runner it uses. When a package is missing, the step fails with the extra
to install, and ``validate`` says so before the run. Checking workflows needs no runner at all.

.. note::

   From version 1.0 on, ``pip install test_pioneer`` will install no runner. Four packages bring
   about 70 others along, which a machine that only validates workflows, or uses one runner, has
   no use for. Workflows and commands stay the same: change the installation to
   ``test_pioneer[all]``, or to the extras you use, at any time before that.

.. note::

   GUI tests require a display environment. In headless CI/CD environments,
   use ``Xvfb`` (X Virtual Framebuffer). See :doc:`docker` for pre-configured
   Docker images.
