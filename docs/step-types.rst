Step Types
==========

The **action** of a step is the key that says what it does. A step has exactly one.

.. list-table::
   :header-rows: 1
   :widths: 22 78

   * - Action
     - What it does
   * - `run`_
     - Runs one script with one runner.
   * - `run_folder`_
     - Runs every script of a folder with one runner.
   * - `parallel_run`_
     - Runs several scripts at the same time, each with its own runner.
   * - `open_program`_
     - Starts a program, such as the server under test.
   * - `close_program`_
     - Stops a program that ``open_program`` started.
   * - `wait_for`_
     - Waits until a URL answers, a port is open or a file exists.
   * - `wait`_
     - Waits a number of seconds.
   * - `open_url`_
     - Opens a URL in the default browser.
   * - `download_file`_
     - Downloads a file.
   * - `unzip_zipfile`_
     - Unpacks a zip archive.
   * - `include`_
     - Takes the steps of another workflow file.

The tables below list the keys that belong to an action. The settings ``continue_on_error``,
``always_run``, ``retry`` and ``tags`` go with every step; those, ``timeout``, ``matrix`` and
``isolated`` are described in :doc:`step-settings`, ``env`` and ``outputs`` in :doc:`variables`.

Running Tests
-------------

run
^^^

.. code-block:: yaml

   - name: api_test
     run: tests/api_test.json
     with: api-runner

.. list-table::
   :header-rows: 1
   :widths: 20 15 65

   * - Key
     - Required
     - Meaning
   * - ``run``
     - Yes
     - The JSON script.
   * - ``with``
     - Yes
     - The runner: ``api-runner``, ``web-runner``, ``load-runner``, ``file-runner``, ``gui-runner``
       or one that a package adds (:doc:`runners`).
   * - ``artifacts``
     - No
     - Files or folders the script writes somewhere else than into its artifact directory, as a list
       of patterns. See :ref:`collecting-files`.
   * - ``timeout``, ``isolated``, ``matrix``, ``env``, ``outputs``
     - No
     - See :doc:`step-settings` and :doc:`variables`.

The runner is called inside the TestPioneer process, so the ``run`` steps of a workflow share what it
keeps, such as an open browser. With ``isolated: true`` or a time limit it is a process of its own.

run_folder
^^^^^^^^^^

.. code-block:: yaml

   - name: regression
     run_folder: tests/regression/
     with: web-runner

Runs every ``*.json`` file of the folder, in the order of their names. The keys are those of `run`_,
with ``run_folder`` for the folder.

parallel_run
^^^^^^^^^^^^

.. code-block:: yaml

   - name: api_and_load
     parallel_run:
       runners: ["api-runner", "load-runner"]
       scripts: ["tests/api.json", "tests/load.json"]
     timeout: 600

Starts one process per script and waits for all of them. A runner that fails makes the step and the
run fail, but the steps after it run.

.. list-table::
   :header-rows: 1
   :widths: 20 15 65

   * - Key
     - Required
     - Meaning
   * - ``runners``
     - Yes
     - The runners, one per script and in the same order.
   * - ``scripts``
     - Yes
     - The JSON scripts.
   * - ``max_parallel``
     - No
     - How many may run at the same time; the next one starts when one ends. All start together by
       default.
   * - ``artifacts``
     - No
     - One list of patterns per script, in the same order. See :ref:`collecting-files`.
   * - ``executor_path``
     - No
     - The Python interpreter for the runners. Defaults to the one TestPioneer runs with.
   * - ``timeout``, ``matrix``, ``env``, ``outputs``
     - No
     - Written beside ``parallel_run``, not inside it. ``timeout`` limits all scripts together.

Programs
--------

open_program
^^^^^^^^^^^^

.. code-block:: yaml

   - name: start_server
     open_program: python server.py --port 8080
     redirect_stdout: server_out.log
     redirect_stderr: server_err.log

Starts the program and goes on at once. Follow it with `wait_for`_ to go on when it is ready.

.. list-table::
   :header-rows: 1
   :widths: 20 15 65

   * - Key
     - Required
     - Meaning
   * - ``open_program``
     - Yes
     - The program with its arguments. No shell is involved, so ``&&``, pipes and ``*`` have no
       meaning.
   * - ``redirect_stdout``, ``redirect_stderr``
     - No
     - Files for its output. Output that is not redirected is discarded.
   * - ``env``
     - No
     - Environment variables for the program (:doc:`variables`).

- ``python -m test_pioneer run`` closes, when it ends, the programs that no step closed. With ``-e``
  and ``execute_yaml`` they keep running, so that a later call in the same process can close them;
  ``RunOptions(close_programs=True)`` closes them there too.
- The step fails when a program opened under the same name is still open.

close_program
^^^^^^^^^^^^^

.. code-block:: yaml

   - name: stop_server
     close_program: start_server
     always_run: true

The value is the ``name`` of the ``open_program`` step. The step fails when no open program has that
name. With ``always_run`` the program is closed after a failure as well.

Waiting
-------

wait_for
^^^^^^^^

.. code-block:: yaml

   - name: server_is_up
     wait_for:
       url: http://127.0.0.1:8080/health
     timeout: 30

   - name: database_is_up
     wait_for:
       port: 5432

   - name: build_is_done
     wait_for:
       file: build/app.zip

Goes on as soon as what it waits for is there, and fails with what was missing when the time is up.

.. list-table::
   :header-rows: 1
   :widths: 20 20 60

   * - Key
     - Required
     - Meaning
   * - ``url``
     - One of the three
     - An ``http`` or ``https`` URL that must answer with a status below 400. A redirect is an answer
       and is not followed. No proxy is used, and the certificate of an ``https`` URL is verified.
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
     - A file or folder that must exist.
   * - ``timeout``
     - No
     - Beside ``wait_for``: seconds until the step gives up. Defaults to 60.

wait
^^^^

.. code-block:: yaml

   - name: short_pause
     wait: 5

Waits that many whole seconds. To wait for something, use `wait_for`_: it is faster when all is well
and says what was missing when it is not.

Files and URLs
--------------

download_file
^^^^^^^^^^^^^

.. code-block:: yaml

   - name: get_data
     download_file: https://example.com/data.zip
     file_path: downloads/data.zip

``file_path``, where the file is saved, is required. The step needs the ``file`` extra. It fails when
the transfer does not complete. Redirects are not followed, and a URL that points at a private or
loopback address is refused.

unzip_zipfile
^^^^^^^^^^^^^

.. code-block:: yaml

   - name: unpack_data
     unzip_zipfile: true
     zip_file_path: downloads/data.zip
     extract_path: data/
     password: ${{ secrets.DATA_PASSWORD }}

.. list-table::
   :header-rows: 1
   :widths: 20 15 65

   * - Key
     - Required
     - Meaning
   * - ``zip_file_path``
     - Yes
     - The archive.
   * - ``extract_path``
     - No
     - The directory to unpack into. Defaults to the working directory.
   * - ``password``
     - No
     - For an encrypted archive. Take it from a secret (:doc:`variables`); ``validate`` warns about one
       that is written in the workflow.

The step needs the ``file`` extra.

open_url
^^^^^^^^

.. code-block:: yaml

   - name: open_docs
     open_url: https://example.com
     url_open_method: open_new_tab

Opens the URL in the default browser of the system. ``url_open_method`` is ``open`` (default),
``open_new`` for a new window or ``open_new_tab``.

Sharing Steps
-------------

include
^^^^^^^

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

The steps of ``shared/login.yaml`` take the place of this step before anything runs.

- The included file is an ordinary workflow that can also run on its own. Only its steps and its
  ``env`` are taken; its other settings, such as ``report_path``, are ignored.
- Step names must be unique in the whole workflow, so a file can be included only once. It can
  include others.
- A variable is looked up in the ``env`` of the step, of the ``include`` step, of the included file and
  of the workflow, in that order. So ``env`` in the file holds defaults that ``include`` can change.
- ``tags``, ``continue_on_error``, ``always_run`` and ``retry`` on the ``include`` step apply to each
  included step that does not set them itself.
- The file name cannot contain an expression.
