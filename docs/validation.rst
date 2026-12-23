Validation
==========

``validate`` checks a workflow without running it: the YAML itself, its structure against a JSON Schema,
and rules that a schema cannot express, such as unique step names. Every problem is reported with its
line and column. Run it before each commit and at the start of a CI job
(:doc:`continuous-integration`); a broken workflow then fails in seconds.

.. code-block:: bash

   python -m test_pioneer validate tests/test.yaml

For this workflow:

.. code-block:: yaml

   jobs:
     steps:
       - name: api_test
         run: tests/api_test.json
         with: api-runer
       - name: api_test
         wait: "5"

it prints one line per problem, ``file:line:column: severity: path: message [code]``, and exits with
status 1:

.. code-block:: text

   tests/test.yaml:5:13: error: jobs.steps[0].with: 'api-runer' is not one of: gui-runner, web-runner, api-runner, load-runner, file-runner. Did you mean 'api-runner'? [schema-enum]
   tests/test.yaml:6:13: error: jobs.steps[1].name: step name 'api_test' is already used by jobs.steps[0] [duplicate-step-name]
   tests/test.yaml:7:13: error: jobs.steps[1].wait: expected an integer, got a string [schema-type]
   Checked 1 file(s): 3 error(s), 0 warning(s)

.. list-table::
   :header-rows: 1
   :widths: 28 72

   * - Option
     - Meaning
   * - ``--strict``
     - Warnings count as errors.
   * - ``--base_dir DIR``
     - The directory that the paths in the workflow are relative to. Defaults to the current one, as
       when the workflow runs.
   * - ``--no_file_check``
     - Do not check that scripts and folders exist.
   * - ``--format json``
     - Print the problems as JSON, for tools. See :ref:`validate-json`.

``-`` in place of a file reads a workflow from standard input.

Errors and Warnings
-------------------

An **error** is something a run would stop on, or that can never work as written. A **warning** depends
on the machine the check runs on, such as a script that is not there, or is something that a run
ignores, such as an unknown key.

.. list-table::
   :header-rows: 1
   :widths: 28 12 60

   * - Code
     - Severity
     - Meaning
   * - ``yaml-unreadable``
     - error
     - The file is missing, unreadable or not UTF-8.
   * - ``yaml-syntax``
     - error
     - The text is not one valid YAML document.
   * - ``duplicate-key``
     - error
     - A mapping repeats a key; YAML keeps only the last value.
   * - ``schema-type``
     - error
     - A value has the wrong type, for example ``wait: "5"``.
   * - ``schema-required``
     - error
     - ``jobs``, ``steps``, a step ``name``, or ``runners``/``scripts`` of ``parallel_run`` is missing.
   * - ``schema-enum``
     - error
     - A runner, a ``url_open_method``, ``keep_artifacts`` or a report format is not one of the
       known values.
   * - ``schema-min-items``
     - error
     - ``steps``, ``runners`` or ``scripts`` is an empty list.
   * - ``schema-min-length``
     - error
     - A path, URL or name is an empty string.
   * - ``schema-minimum``
     - error
     - ``wait`` is negative, or a ``timeout`` is less than 1.
   * - ``duplicate-step-name``
     - error
     - Two steps share a ``name``.
   * - ``missing-action``
     - error
     - A step has a name but no action key, often because the key is misspelled.
   * - ``conflicting-actions``
     - error
     - A step has several action keys; only the first one would run.
   * - ``missing-required-field``
     - error
     - An action lacks a field it needs: ``with`` for ``run`` and ``run_folder``, ``file_path``
       for ``download_file``, ``zip_file_path`` for ``unzip_zipfile``.
   * - ``wait-for-target``
     - error
     - ``wait_for`` has none or several of ``url``, ``port`` and ``file``, or its ``url`` is not an
       ``http`` or ``https`` one.
   * - ``invalid-expression``
     - error
     - A ``${{ ... }}`` that is not one of the supported expressions, or that is used where none can
       be, such as in ``name``. See :doc:`variables`.
   * - ``repeated-include``
     - error
     - A file that is included more than once, or that includes itself.
   * - ``invalid-env``
     - error
     - A name or a value in ``env`` that cannot be an environment variable.
   * - ``undefined-variable``
     - warning
     - A variable without a default that is not set on this machine. The workflow does not start
       without it.
   * - ``invalid-output``
     - error
     - An entry of ``outputs`` that cannot be read, or whose step an expression could not name.
   * - ``undefined-output``
     - warning
     - An output that no step before this one declares. The workflow does not start without it, unless
       a file that includes this one has the step.
   * - ``invalid-matrix``
     - error
     - A ``matrix`` that cannot be used: a wrong name or value, or too many combinations.
   * - ``plain-text-secret``
     - warning
     - A ``password`` that is written in the workflow.
   * - ``runners-scripts-mismatch``
     - error
     - ``runners`` and ``scripts`` of a ``parallel_run`` step have different lengths.
   * - ``artifacts-scripts-mismatch``
     - error
     - ``artifacts`` and ``scripts`` of a ``parallel_run`` step have different lengths.
   * - ``unknown-key``
     - warning
     - A key that TestPioneer does not read. The closest known key is suggested.
   * - ``unused-field``
     - warning
     - A field that belongs to another action, for example ``with`` on a ``wait`` step, or
       ``status`` in a ``wait_for`` without ``url``.
   * - ``artifact-pattern``
     - warning
     - An ``artifacts`` pattern is absolute or contains ``..``; it would not be used.
   * - ``unknown-program``
     - warning
     - ``close_program`` names a step that no earlier ``open_program`` step has.
   * - ``runner-not-installed``
     - warning
     - The package behind a runner is not installed on this machine.
   * - ``missing-file``
     - warning
     - A script of ``run`` or ``parallel_run``, or the folder of ``run_folder``, does not exist
       below ``--base_dir``. A path that an earlier ``download_file`` or ``unzip_zipfile`` step
       creates is not reported.

.. _validate-json:

JSON Output
-----------

``--format json`` prints one object:

.. code-block:: json

   {
     "schema_version": "1.4.0",
     "ok": false,
     "files": [
       {
         "source": "tests/test.yaml",
         "ok": false,
         "errors": 1,
         "warnings": 0,
         "diagnostics": [
           {
             "severity": "error",
             "code": "schema-type",
             "message": "expected an integer, got a string",
             "path": ["jobs", "steps", 1, "wait"],
             "pointer": "jobs.steps[1].wait",
             "line": 7,
             "column": 13,
             "source": "schema"
           }
         ]
       }
     ]
   }

``line`` and ``column`` start at 1 and are ``null`` when a problem has no position, as for a file that
cannot be read. ``source`` is ``yaml``, ``schema`` or ``lint``. The top-level ``ok`` follows the exit
status, so it is ``false`` for a warning under ``--strict``.

.. _check-unsaved-text:

Checking Text That Is Not Saved
-------------------------------

An editor can check what the user is typing without writing it to disk:

.. code-block:: bash

   python -m test_pioneer validate --format json --base_dir path/to/project - < buffer.yml

The text is read as UTF-8. ``--base_dir`` says where the scripts are, since standard input has no
location of its own, and ``source`` is ``<stdin>``.

In Python
---------

.. code-block:: python

   from test_pioneer import lint_yaml

   result = lint_yaml("tests/test.yaml")
   for problem in result.errors:
       print(problem.line, problem.column, problem.code, problem.message)

``lint_yaml`` does what the command does; ``validate_yaml`` leaves the lint rules out. See
:doc:`api-reference`.

.. _json-schema:

JSON Schema
-----------

The schema of the workflow file is published as ``schema/testpioneer.schema.json`` (JSON Schema draft
2020-12), and ``python -m test_pioneer schema`` prints the one of the installed version. With it, an
editor completes keys and runner names (:doc:`yaml-configuration`).

Its ``version`` follows semantic versioning: the minor part grows when something is added, the major part
when a workflow that used to be valid no longer is. The schema covers structure and types. The codes
above that do not start with ``schema-`` or ``yaml-`` are found by ``validate`` only, not by a tool that
knows just the schema.
