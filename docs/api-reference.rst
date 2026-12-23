Python API
==========

Everything here is imported from ``test_pioneer``. ``execute_yaml`` runs a workflow, ``compare_reports``
compares runs, ``create_template_dir`` creates a starter project; the other functions check a workflow
without running it.

.. code-block:: python

   from test_pioneer import RunOptions, execute_yaml, lint_yaml

   if lint_yaml("tests/test.yaml").ok:
       result = execute_yaml("tests/test.yaml", options=RunOptions(tags=["smoke"]))
       print(result.status.value, result.summary())

Functions that read a workflow take ``stream`` and ``yaml_type``: a path with ``"File"``, the default, or
the YAML text itself with ``"String"``. Another ``yaml_type`` raises ``WrongInputException``.

Running
-------

execute_yaml
^^^^^^^^^^^^

.. code-block:: python

   execute_yaml(stream, yaml_type="File", options=None) -> RunResult

Runs a workflow and returns what happened.

``options`` is a ``RunOptions``. A field that is left out is taken from the key of the same name in the
workflow, then from its default.

.. list-table::
   :header-rows: 1
   :widths: 28 72

   * - Field of ``RunOptions``
     - Meaning
   * - ``run_id``
     - Name of the run (:doc:`artifacts`).
   * - ``artifacts_path``, ``keep_artifacts``
     - Where artifacts go and what is kept.
   * - ``report_path``, ``report_formats``
     - Where the report goes, and its formats as a list.
   * - ``report_folder``
     - A folder below the report directory, for runs that must not replace each other's reports.
   * - ``tags``, ``skip_tags``
     - Lists of tags to select steps by (:ref:`tags`).
   * - ``close_programs``
     - ``True`` closes, when the run ends, the programs that no step closed. Off by default; the command
       ``run`` switches it on.

The ``RunResult`` (:ref:`run-result`) has:

.. list-table::
   :header-rows: 1
   :widths: 28 72

   * - Attribute
     - Content
   * - ``run_id``, ``status``
     - ``status`` is ``Status.PASSED``, ``FAILED``, ``ERROR`` or ``CANCELLED``.
   * - ``steps``
     - A ``StepResult`` per step: ``name``, ``action``, ``status``, ``message``, ``attempts``, ``flaky`` and its
       times.
   * - ``runners``
     - A ``RunnerResult`` per runner execution: ``runner``, ``script``, ``step``, ``status``, ``exit_code``,
       ``message``, ``artifact_dir``, ``artifacts``, ``report``, ``cases``, ``retried`` and its times. A case has a
       ``name``, a ``status`` and a ``message``.
   * - ``artifact_dir``
     - The artifact directory of the run, or ``None`` when nothing was kept.
   * - ``reports``
     - The report files that were written.
   * - ``warnings``
     - Problems that did not change the outcome.
   * - ``summary()``, ``case_summary()``
     - Runner executions and recorded tests, counted by status.
   * - ``flaky_steps()``
     - The steps that passed only on a later attempt.
   * - ``to_dict()``
     - The content of the JSON report.

It raises

- ``YamlException`` when the workflow, or an option such as ``keep_artifacts``, cannot be used;
- ``WrongInputException`` for a ``run_id`` that is not a safe directory name;
- ``ExecutorException`` when the screen recording cannot be set up;
- and whatever a step raised, such as ``FileNotFoundError``, once the run is recorded and its
  ``always_run`` steps are done.

A failed test raises nothing: look at ``status``.

compare_reports
^^^^^^^^^^^^^^^

.. code-block:: python

   compare_reports(paths) -> list[Comparison]

Compares the newest run of each workflow with the runs before it (:ref:`comparing-runs`). ``paths`` are JSON
reports or manifests. A ``Comparison`` has ``workflow``, ``run_id``, ``earlier`` (the number of runs before), the
lists ``new_failures``, ``still_failing``, ``fixed``, ``flaky`` and ``slower``, whose entries have a ``name`` and a
``detail``, and ``to_dict()``. A file that is not a report raises ``WrongInputException``.

.. code-block:: python

   for comparison in compare_reports(["history/1.json", "history/2.json"]):
       for finding in comparison.new_failures:
           print(finding.name, finding.detail)

create_template_dir
^^^^^^^^^^^^^^^^^^^

.. code-block:: python

   create_template_dir(project_path=None, parent_name=".TestPioneer") -> None

Creates the starter project of ``init`` in ``project_path``, by default the working directory, in a folder
named ``parent_name``.

Checking
--------

lint_yaml
^^^^^^^^^

.. code-block:: python

   lint_yaml(stream, yaml_type="File", options=None) -> ValidationResult

Checks the syntax, the structure and the lint rules, as the command ``validate`` does.

.. code-block:: python

   from pathlib import Path
   from test_pioneer.validation import LintOptions

   result = lint_yaml("tests/test.yaml", options=LintOptions(base_dir=Path("project")))
   for problem in result.diagnostics:
       print(f"{problem.line}:{problem.column} {problem.severity.value} {problem.message}")

``LintOptions`` has ``base_dir``, the directory that paths are relative to, by default the current one, and
``check_files``; ``False`` does not look whether scripts exist.

.. list-table::
   :header-rows: 1
   :widths: 28 72

   * - ``ValidationResult``
     - Content
   * - ``ok``
     - ``True`` when there is no error. Warnings do not count.
   * - ``diagnostics``
     - Every ``Diagnostic`` in document order; ``errors`` and ``warnings`` are those of each kind.
   * - ``source``
     - The file path, or ``None`` for YAML text.
   * - ``to_dict()``
     - The form that ``validate --format json`` prints.

A ``Diagnostic`` has ``severity`` (``Severity.ERROR`` or ``Severity.WARNING``), ``code`` (:doc:`validation`),
``message``, ``path`` (a tuple such as ``("jobs", "steps", 0, "with")``), ``line`` and ``column``, which start at 1
or are ``None``, and ``source`` (``"yaml"``, ``"schema"`` or ``"lint"``).

A file that cannot be read and a mistake in the YAML are diagnostics too; they raise nothing.

validate_yaml
^^^^^^^^^^^^^

.. code-block:: python

   validate_yaml(stream, yaml_type="File") -> ValidationResult

Checks the syntax and the structure only, without the lint rules.

load_yaml
^^^^^^^^^

.. code-block:: python

   load_yaml(stream, yaml_type="File") -> YamlDocument

Reads a workflow and keeps the position of every key and value.

.. list-table::
   :header-rows: 1
   :widths: 38 62

   * - ``YamlDocument``
     - Content
   * - ``data``
     - The parsed YAML, or ``None``.
   * - ``parsed``
     - ``False`` when the text could not be read or parsed.
   * - ``diagnostics``
     - Mistakes in the syntax and repeated keys.
   * - ``positions.locate(path, on_key=False)``
     - The ``(line, column)`` of a path, or of its nearest parent when it does not exist.
   * - ``source``
     - The file path, or ``None`` for YAML text.

get_yaml_schema
^^^^^^^^^^^^^^^

.. code-block:: python

   get_yaml_schema() -> dict

Returns the JSON Schema of the workflow file (:ref:`json-schema`) as a new ``dict``. Its ``version`` is the
version of the schema.
