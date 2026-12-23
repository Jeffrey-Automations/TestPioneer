Command Line
============

.. list-table::
   :header-rows: 1
   :widths: 42 58

   * - Command
     - What it does
   * - ``python -m test_pioneer run FILE...``
     - Runs workflows and exits with their result
   * - ``python -m test_pioneer run --dry_run FILE...``
     - Lists the steps that would run
   * - ``python -m test_pioneer validate FILE...``
     - Checks workflows without running them
   * - ``python -m test_pioneer compare REPORT...``
     - Shows what changed since the runs before
   * - ``python -m test_pioneer init``
     - Creates a starter project
   * - ``python -m test_pioneer schema``
     - Prints the JSON Schema of the workflow file
   * - ``python -m test_pioneer -e FILE``
     - Runs one workflow and exits with 0 whatever happened

``--help`` after a command lists its options. Where a command takes files, a pattern such as
``tests/*.yaml`` works in every shell, also in those of Windows.

.. _exit-status:

Exit Status
-----------

.. list-table::
   :header-rows: 1
   :widths: 15 28 28 29

   * - Status
     - ``run``
     - ``validate``
     - ``compare``
   * - 0
     - Every run passed
     - No error
     - The runs were compared
   * - 1
     - A run did not pass, or a file cannot be read
     - An error, or with ``--strict`` a warning
     - A file is not a report, or with ``--fail_on_new`` there is a new failure
   * - 2
     - The command line is wrong
     - The command line is wrong
     - The command line is wrong

run
---

.. code-block:: bash

   python -m test_pioneer run tests/test.yaml

.. list-table::
   :header-rows: 1
   :widths: 35 65

   * - Option
     - Meaning
   * - ``--tags TAGS``
     - Run only the steps with one of these comma-separated tags, and those without tags
       (:ref:`tags`).
   * - ``--skip_tags TAGS``
     - Leave out the steps with one of these tags.
   * - ``--dry_run``
     - List the steps and run none of them.
   * - ``--report_path DIR``
     - Directory of the report.
   * - ``--report_formats FORMATS``
     - Comma-separated out of ``json``, ``html``, ``junit`` and ``markdown``, or ``none``.
   * - ``--artifacts_path DIR``
     - Directory that receives ``<run-id>/``.
   * - ``--keep_artifacts WHEN``
     - ``on_failure``, ``always`` or ``never``.
   * - ``--run_id ID``
     - Name of the run, instead of a generated one (:doc:`artifacts`).

An option takes precedence over the key of the same name in the workflow. Programs that the workflow
opened and did not close are closed when it ends.

At the end the command prints the result of the run, each step that did not pass with the reason, and
where the reports are.

Several Workflows
^^^^^^^^^^^^^^^^^

.. code-block:: bash

   python -m test_pioneer run tests/api.yaml tests/web.yaml

.. code-block:: text

   == tests/api.yaml
   Run 20261223T101500Z-7d30a1f4-1 passed: 1 runner execution(s) (1 passed)
   Report: report/api/testpioneer-report.json
   Report: report/api/testpioneer-report.html
   == tests/web.yaml
   ...
   2 of 2 workflow(s) passed

- They run one after the other. One that fails, or that cannot be read, does not keep the ones after it
  from running.
- Each has a report folder of its own, named after its file, and a run ID that ends in ``-1``, ``-2`` and
  so on.
- The options apply to every file. A file in which no step has the tag of ``--tags`` is an error.

Dry Run
^^^^^^^

.. code-block:: bash

   python -m test_pioneer run --dry_run tests/test.yaml

.. code-block:: text

   == tests/test.yaml
   1. start_site: open_program python -m http.server 8765 --bind 127.0.0.1
   2. wait_for_site: wait_for url http://127.0.0.1:8765/site/index.html
   3. api_smoke: run tests/api_smoke.json
   4. api_and_load: parallel_run tests/api_pages.json, tests/load_home.json
   5. stop_site: close_program start_site

The list shows the steps after ``include``, ``tags`` and ``matrix`` are applied. Expressions are shown as
they are written: a dry run needs no variable and shows no value.

validate
--------

See :doc:`validation`.

compare
-------

See :ref:`comparing-runs`.

init
----

Creates ``.TestPioneer`` in the current directory, with a workflow that runs as it is, its script, and
examples to copy. Nothing is changed when the directory exists already; the command then exits with
status 1.

.. code-block:: bash

   python -m test_pioneer init
   python -m test_pioneer run .TestPioneer/.TestPioneer.yml

schema
------

Prints the JSON Schema that the installed version checks workflows with (:ref:`json-schema`).

.. _execute-option:

The ``-e`` Option
-----------------

``python -m test_pioneer -e FILE`` is the command of earlier versions, kept for the tools that use it.
It writes the same files as ``run``, but exits with status 0 whatever the steps did, takes no options and
leaves the programs that the workflow opened running. Use ``run`` for everything new.
