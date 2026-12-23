The Workflow File
=================

A workflow is a YAML file with a list of steps. The settings above the list apply to the whole run,
and all of them are optional.

.. code-block:: yaml

   pioneer_log: "test_pioneer.log"
   timeout: 1800
   env:
     BASE_URL: http://127.0.0.1:8080

   jobs:
     steps:
       - name: server_is_up
         wait_for:
           url: ${{ env.BASE_URL }}/health

       - name: api_test
         run: tests/api_test.json
         with: api-runner

Top-Level Keys
--------------

.. list-table::
   :header-rows: 1
   :widths: 20 18 62

   * - Key
     - Default
     - Meaning
   * - ``jobs``
     - Required
     - Holds ``steps``, the list of steps.
   * - ``env``
     - None
     - Environment variables for every runner and program the workflow starts, also usable in the
       file itself. See :doc:`variables`.
   * - ``timeout``
     - No limit
     - Seconds the whole workflow may take. See :ref:`time-limits`.
   * - ``pioneer_log``
     - None
     - File that receives the log of the steps.
   * - ``recording_path``
     - None
     - File, without extension, for a screen recording of the run. Needs the ``gui`` extra and a
       display.
   * - ``report_path``
     - ``report``
     - Directory of the report. See :doc:`reports`.
   * - ``report_formats``
     - ``[json, html]``
     - Any of ``json``, ``html``, ``junit`` and ``markdown``. An empty list writes no report.
   * - ``artifacts_path``
     - ``artifacts``
     - Directory that receives ``<run-id>/`` with the files of a run. See :doc:`artifacts`.
   * - ``keep_artifacts``
     - ``on_failure``
     - What is kept when the run ends: ``on_failure`` what did not pass, ``always`` everything,
       ``never`` nothing.

Options of the command line, such as ``--report_path``, take precedence over the file.

Steps
-----

A step has a ``name`` and one **action**, the key that says what it does:

.. code-block:: yaml

   - name: api_test                 # required, and used once in the workflow
     run: tests/api_test.json       # the action
     with: api-runner               # a key that belongs to this action
     continue_on_error: true        # a setting that every step takes

:doc:`step-types` describes the actions, :doc:`step-settings` the settings.

- Steps run one after the other, in the order of the file. ``parallel_run`` is the way to do several
  things at once.
- A step that fails stops the run: the steps after it are cancelled, except those with
  ``always_run``. A runner that ran to its end and reports failed *tests* makes the run fail too, but
  the steps after it run. See :ref:`failed-steps`.
- Names must be unique, also across the files that ``include`` brings in. ``close_program`` and
  ``${{ steps.NAME.OUTPUT }}`` refer to a step by its name.
- A key that TestPioneer does not know is ignored when the workflow runs, and reported by
  ``validate`` (:doc:`validation`).

Paths
-----

Every path in a workflow is relative to the directory TestPioneer is started in, not to the workflow
file. This is also true for a file that another one includes. Start it in the root of the project.

A Longer Example
----------------

It prepares data, tests against a server, tries a test again that sometimes fails, and cleans up
whatever happens:

.. code-block:: yaml

   timeout: 1800
   report_formats: [json, html, junit]
   env:
     BASE_URL: "http://127.0.0.1:${{ env.PORT || '8080' }}"

   jobs:
     steps:
       - name: get_data
         download_file: https://example.com/data.zip
         file_path: downloads/data.zip

       - name: unpack_data
         unzip_zipfile: true
         zip_file_path: downloads/data.zip
         extract_path: data/
         password: ${{ secrets.DATA_PASSWORD }}

       - name: start_server
         open_program: python server.py --port ${{ env.PORT || '8080' }}
         redirect_stderr: server_err.log

       - name: server_is_up
         wait_for:
           url: ${{ env.BASE_URL }}/health
         timeout: 30

       - name: api_and_load
         parallel_run:
           runners: ["api-runner", "load-runner"]
           scripts: ["tests/api.json", "tests/load.json"]
         timeout: 600

       - name: checkout
         run: tests/checkout.json
         with: web-runner
         matrix:
           BROWSER: [chrome, firefox]
         retry: 1
         tags: [slow]

       - name: stop_server
         close_program: start_server
         always_run: true

Help from the Editor
--------------------

An editor with a YAML language server completes keys and runner names, and marks mistakes, when the
first line of the workflow names the schema:

.. code-block:: yaml

   # yaml-language-server: $schema=https://raw.githubusercontent.com/Jeffrey-Automations/TestPioneer/main/schema/testpioneer.schema.json

`PyBreeze <https://github.com/Jeffrey-Automations/PyBreeze>`_ is the visual editor of this tool
family. To build this into another editor, see :ref:`check-unsaved-text`.
