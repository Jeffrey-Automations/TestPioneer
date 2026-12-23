Step Types
==========

Each step in the YAML workflow is identified by its action key. Below is a detailed
reference of all available step types, followed by the settings that decide whether a step runs
and how long it may take.

include
-------

Take the steps of another workflow file, for example a login that several workflows need.

.. code-block:: yaml

   jobs:
     steps:
       - name: login
         include: shared/login.yaml
         env:
           LOGIN_USER: alice

       - name: api_test
         run: tests/api_test.json
         with: api-runner

.. list-table::
   :header-rows: 1
   :widths: 20 15 65

   * - Parameter
     - Required
     - Description
   * - ``include``
     - Yes
     - The workflow file, relative to the working directory, as every path in a workflow and in the
       files it includes. No variables here.
   * - ``env``
     - No
     - Variables for the included steps (:doc:`variables`).

- The steps of the file take the place of this one before anything runs. Their names must be unique
  in the whole workflow, so a file can be included only once. It can include others.
- The file is an ordinary workflow that can also run on its own. When it is included, only its steps
  and its ``env`` count; its other settings, such as ``report_path`` and ``timeout``, are ignored.
- A variable is looked up in the ``env`` of the step, of the ``include`` step, of the included file and
  of the workflow, in that order. So ``env`` in the file holds defaults that the ``include`` step can
  change.
- ``tags``, ``continue_on_error``, ``always_run`` and ``retry`` on the ``include`` step apply to each included step that
  does not set them itself.

run
---

Execute a single JSON test script using a specified runner.

.. code-block:: yaml

   - name: my_test
     run: tests/api_test.json
     with: api-runner

.. list-table::
   :header-rows: 1
   :widths: 20 15 65

   * - Parameter
     - Required
     - Description
   * - ``run``
     - Yes
     - Path to the JSON test file (relative to current working directory).
   * - ``with``
     - Yes
     - Runner to use: ``gui-runner``, ``web-runner``, ``api-runner``, ``load-runner`` or ``file-runner``.
   * - ``artifacts``
     - No
     - Files or folders the runner writes, as patterns relative to the working directory. They
       are copied into the runner's artifact directory, where its report is read. See
       :doc:`reports`.
   * - ``timeout``
     - No
     - Seconds the step may take. See `Time Limits`_.
   * - ``isolated``
     - No
     - ``true`` runs the runner as a sub-process. See `Isolated Runners`_.
   * - ``env``
     - No
     - Environment variables for the runner. See :doc:`variables`.

run_folder
----------

Execute all JSON files inside a specified folder using a single runner.

.. code-block:: yaml

   - name: run_all_tests
     run_folder: tests/regression/
     with: web-runner

.. list-table::
   :header-rows: 1
   :widths: 20 15 65

   * - Parameter
     - Required
     - Description
   * - ``run_folder``
     - Yes
     - Path to the folder containing JSON test files.
   * - ``with``
     - Yes
     - Runner to use.
   * - ``artifacts``
     - No
     - Files or folders the runner writes, as patterns relative to the working directory. They
       are copied into the runner's artifact directory, where its report is read. See
       :doc:`reports`.
   * - ``timeout``
     - No
     - Seconds the step may take. See `Time Limits`_.
   * - ``isolated``
     - No
     - ``true`` runs the runner as a sub-process. See `Isolated Runners`_.
   * - ``env``
     - No
     - Environment variables for the runner. See :doc:`variables`.

parallel_run
------------

Run multiple scripts concurrently, each with its own runner. Scripts are launched as
separate sub-processes and monitored until all complete.

.. code-block:: yaml

   - name: parallel_tests
     parallel_run:
       runners: ["web-runner", "api-runner"]
       scripts: ["./tests/web.json", "./tests/api.json"]
       executor_path: /usr/bin/python3    # optional

.. list-table::
   :header-rows: 1
   :widths: 20 15 65

   * - Parameter
     - Required
     - Description
   * - ``runners``
     - Yes
     - List of runner types. Must match the length of ``scripts``.
   * - ``scripts``
     - Yes
     - List of script file paths. Each script runs with its corresponding runner.
   * - ``executor_path``
     - No
     - Custom Python executable path. Defaults to ``sys.executable``.
   * - ``max_parallel``
     - No
     - How many scripts may run at the same time. The next one starts when one ends. All of them
       start together by default.
   * - ``artifacts``
     - No
     - What each runner writes: one list of patterns per script, in the same order as
       ``scripts``. See :doc:`reports`.

``timeout``, beside ``parallel_run`` rather than inside it, limits how long all of them may take
together. See `Time Limits`_. ``env``, also beside it, holds environment variables for all of them
(:doc:`variables`).

Each runner's exit code and output are recorded in the run result (:doc:`artifacts`). A runner
that fails makes the step and the run ``failed``, but does not stop the steps after it.

wait
----

Pause execution for a specified number of seconds.

.. code-block:: yaml

   - name: wait_5s
     wait: 5

.. list-table::
   :header-rows: 1
   :widths: 20 15 65

   * - Parameter
     - Required
     - Description
   * - ``wait``
     - Yes
     - Number of seconds to wait (integer).

To wait for something to be ready, use ``wait_for``: it goes on as soon as it can and says what
was missing when it cannot.

wait_for
--------

Wait until a URL answers, a port accepts connections or a file exists.

.. code-block:: yaml

   - name: server_is_up
     wait_for:
       url: http://127.0.0.1:8080/health
     timeout: 30

   - name: database_is_up
     wait_for:
       port: 5432
       host: 127.0.0.1

   - name: build_is_done
     wait_for:
       file: build/app.zip

.. list-table::
   :header-rows: 1
   :widths: 20 15 65

   * - Parameter
     - Required
     - Description
   * - ``url``
     - One of the three
     - An ``http`` or ``https`` URL. It is ready when it answers with a status below 400; a
       redirect is an answer and is not followed. The connection is direct, without a proxy, and
       the certificate of an ``https`` URL is verified.
   * - ``status``
     - No
     - With ``url``: the one status it must answer with instead.
   * - ``port``
     - One of the three
     - A TCP port that must accept a connection.
   * - ``host``
     - No
     - With ``port``: the machine it is on. Defaults to ``127.0.0.1``.
   * - ``file``
     - One of the three
     - A file or folder that must exist, relative to the working directory.
   * - ``timeout``
     - No
     - Beside ``wait_for``: seconds until the step gives up and fails. Defaults to 60.

open_url
--------

Open a URL in the system's default web browser.

.. code-block:: yaml

   - name: open_docs
     open_url: https://example.com
     url_open_method: open_new_tab

.. list-table::
   :header-rows: 1
   :widths: 20 15 65

   * - Parameter
     - Required
     - Description
   * - ``open_url``
     - Yes
     - The URL to open.
   * - ``url_open_method``
     - No
     - Method: ``open`` (default), ``open_new``, or ``open_new_tab``.

download_file
-------------

Download a file from a URL to a local path.

.. code-block:: yaml

   - name: download_asset
     download_file: https://example.com/asset.zip
     file_path: ./downloads/asset.zip

.. list-table::
   :header-rows: 1
   :widths: 20 15 65

   * - Parameter
     - Required
     - Description
   * - ``download_file``
     - Yes
     - URL of the file to download.
   * - ``file_path``
     - Yes
     - Local path to save the downloaded file.

The step fails, and the steps after it do not run, when the URL is refused or the transfer does
not complete. Redirects are not followed, and a URL that points at a private or loopback address
is refused.

open_program
------------

Launch an external program. The process is registered by step name and can be closed
later using ``close_program``.

.. code-block:: yaml

   - name: launch_server
     open_program: ./server.exe
     redirect_stdout: server_out.log
     redirect_stderr: server_err.log

.. list-table::
   :header-rows: 1
   :widths: 20 15 65

   * - Parameter
     - Required
     - Description
   * - ``open_program``
     - Yes
     - Path or command to the program to launch.
   * - ``redirect_stdout``
     - No
     - File path to redirect standard output. Output that is not redirected is discarded.
   * - ``redirect_stderr``
     - No
     - File path to redirect standard error. Output that is not redirected is discarded.
   * - ``env``
     - No
     - Environment variables for the program. See :doc:`variables`.

A program that no step closed is closed when ``python -m test_pioneer run`` ends. With ``-e`` and
``execute_yaml`` it keeps running, so that a later ``execute_yaml`` call in the same process can
close it; ``RunOptions(close_programs=True)`` closes it there too.

The step fails when a program opened under the same name, by this or an earlier ``execute_yaml``
call in the same process, has not been closed yet.

close_program
-------------

Terminate a program that was previously launched by ``open_program``. Uses the step
``name`` of the ``open_program`` step as the identifier.

.. code-block:: yaml

   - name: stop_server
     close_program: launch_server

.. list-table::
   :header-rows: 1
   :widths: 20 15 65

   * - Parameter
     - Required
     - Description
   * - ``close_program``
     - Yes
     - The ``name`` of the ``open_program`` step to close.

The step fails when no open program has that name.

unzip_zipfile
-------------

Extract a zip archive.

.. code-block:: yaml

   - name: extract_archive
     unzip_zipfile: true
     zip_file_path: ./downloads/asset.zip
     extract_path: ./assets/
     password: ${{ secrets.ASSET_PASSWORD }}

.. list-table::
   :header-rows: 1
   :widths: 20 15 65

   * - Parameter
     - Required
     - Description
   * - ``zip_file_path``
     - Yes
     - Path to the zip file.
   * - ``extract_path``
     - No
     - Directory to extract into. Defaults to current directory.
   * - ``password``
     - No
     - Password for encrypted zip files. Keep it in an environment variable: see :doc:`variables`.

Failed Steps
------------

A step that fails stops the run: the steps after it are recorded as ``cancelled``. Two settings,
which every step type takes, change that:

.. code-block:: yaml

   jobs:
     steps:
       - name: start_server
         open_program: ./server.exe

       - name: optional_data
         download_file: https://example.com/data.zip
         file_path: data.zip
         continue_on_error: true

       - name: api_test
         run: tests/api_test.json
         with: api-runner

       - name: stop_server
         close_program: start_server
         always_run: true

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Setting
     - Effect when ``true``
   * - ``continue_on_error``
     - The steps after this one run although it failed.
   * - ``always_run``
     - This step runs although an earlier step stopped the run, or the workflow timed out. Use it
       for steps that clean up.

Neither changes the result: a step that failed still fails the run and the exit status of
``python -m test_pioneer run``. An exception, for example from a program that does not exist, is
raised once the ``always_run`` steps are done; with ``continue_on_error`` it is only recorded.

A *test* that fails is different from a *step* that fails. A runner that ran to its end and
reported failed tests makes the run ``failed``, but the steps after it run.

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
after the other and are reported one by one. The variables of the matrix are environment variables
of the step, as those of ``env`` are (:doc:`variables`): its texts, its ``env`` and the runner can use them.

- ``run``, ``run_folder``, ``parallel_run``, ``download_file``, ``unzip_zipfile`` and ``wait_for`` steps can have a
  matrix, with 256 combinations at most.
- Every other setting of the step applies to each combination. As for any step, one that fails stops
  the ones after it; ``continue_on_error: true`` lets the other combinations run.
- The values are texts, numbers, ``true`` or ``false``, without expressions. A step with a matrix cannot have
  ``outputs``.

Trying Again
------------

``retry`` says how often a step is tried again after it failed, whether the step itself or one of its
tests did. Every step type takes it:

.. code-block:: yaml

   - name: checkout_test
     run: tests/checkout.json
     with: web-runner
     retry: 2                # three attempts at most

- The last attempt is the result of the step. The ones before it stay in the report, marked as tried
  again, and are not counted; the JUnit report leaves them out.
- A step that passes after a failed attempt is **flaky**. The run passes, but the summary line, the
  reports and ``flaky`` in the JSON report name the step, its message says why it failed before, and
  the artifacts of the failed attempts are kept as those of a failed run are.
- ``timeout`` applies to each attempt. Once the ``timeout`` of the workflow has passed, no further
  attempt starts.
- A step is run again as it is: what the first attempt changed, for example in a database, is still
  changed.

Time Limits
-----------

``timeout`` is a whole number of seconds. On a ``run``, ``run_folder``, ``parallel_run`` or
``wait_for`` step it limits that step; at the top level of the workflow it limits all of them
together:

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
- When the workflow's time is up, the step in progress is stopped and the ones after it do not
  run, except those with ``always_run``. The workflow's limit does not apply to those; give one that
  could hang a ``timeout`` of its own.
- ``open_url``, ``download_file`` and ``unzip_zipfile`` cannot be interrupted. The workflow's limit is
  checked when they are done.

Isolated Runners
----------------

A ``run`` or ``run_folder`` step normally calls its runner inside the TestPioneer process, so the
steps of a workflow share what the runner keeps, such as a browser that is open. Such a call
cannot be stopped. With ``isolated: true`` the runner is a sub-process, as in ``parallel_run``:

.. code-block:: yaml

   - name: prepare_files
     run: tests/prepare_files.json
     with: file-runner
     isolated: true

A failed action makes the runner execution and the run ``failed`` either way. The scripts of an
isolated ``run_folder`` step run one after another, each as a runner execution of its own; called
inside the process, the folder is one execution. A step with a time limit, its own or the workflow's, always runs this way. Starting a
process for each script takes longer than calling the runner.

Tags
----

``tags`` labels a step, so that a run can be limited to some steps or leave some out:

.. code-block:: yaml

   jobs:
     steps:
       - name: start_server
         open_program: ./server.exe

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

In Python: ``RunOptions(tags=["smoke"], skip_tags=["slow"])``.
