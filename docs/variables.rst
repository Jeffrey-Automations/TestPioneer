Variables and Secrets
=====================

A workflow can take values from environment variables, so one file works on every machine and
holds no credentials.

.. code-block:: yaml

   env:
     BASE_URL: "http://127.0.0.1:${{ env.PORT || '8080' }}"

   jobs:
     steps:
       - name: start_server
         open_program: python server.py --port ${{ env.PORT || '8080' }}

       - name: server_is_up
         wait_for:
           url: ${{ env.BASE_URL }}/health

       - name: load_test
         run: tests/load.json
         with: load-runner
         env:
           API_TOKEN: ${{ secrets.API_TOKEN }}

       - name: extract_data
         unzip_zipfile: true
         zip_file_path: data.zip
         password: ${{ secrets.ZIP_PASSWORD }}

       - name: stop_server
         close_program: start_server
         always_run: true

Expressions
-----------

.. list-table::
   :header-rows: 1
   :widths: 40 60

   * - Expression
     - Value
   * - ``${{ env.NAME }}``
     - The variable ``NAME``: from the step's ``env``, else the workflow's ``env``, else the
       environment TestPioneer was started in.
   * - ``${{ env.NAME || 'text' }}``
     - The same, or the text when the variable is not set or empty.
   * - ``${{ secrets.NAME }}``
     - The variable ``NAME`` of the environment TestPioneer was started in. Its value is masked.
       It takes a default too.
   * - ``${{ steps.STEP.OUTPUT }}``
     - A value that an earlier step has handed over; see `Outputs of Steps`_. It takes a default too.

There are no other expressions: no operators, functions or conditions.

- An expression can be used in any text value, more than once and next to other text. It cannot be
  used in ``name``, ``close_program``, ``include``, ``tags`` and ``matrix``, and not where a number, ``true``/``false`` or one of a
  fixed list of words is expected, such as ``timeout`` or ``with``.
- All variables and secrets are replaced before the first step runs. A variable that is not set stops
  the workflow there, so a run never fails halfway because of one. The outputs of steps follow when the
  step that uses them starts; whether an earlier step declares them is checked before the first step.
- The YAML is parsed first and the values are put in afterwards. Whatever a variable holds, it cannot
  add a step or a key to the workflow, and an expression in it is not evaluated.
- Quote an expression inside ``[...]`` or ``{...}``: ``["${{ env.SCRIPT }}"]``.

env
---

``env`` is a mapping of names to texts, numbers, ``true`` or ``false``. At the top level it applies to
the whole workflow; on a ``run``, ``run_folder``, ``parallel_run`` or ``open_program`` step it applies to
that step and wins over the top level. On an ``include`` step it applies to the included steps
(:doc:`step-types`).

The variables are part of the environment of every runner and program the workflow starts. A
runner that is called inside the TestPioneer process sees them for the length of the call.
Whether a runner's script can use them depends on the runner:

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Runner
     - In a script
   * - ``load-runner``
     - ``${env.NAME}``
   * - ``web-runner``
     - ``${ENV.NAME}``
   * - ``api-runner``, ``file-runner``, ``gui-runner``
     - No placeholder for environment variables.

Outputs of Steps
----------------

A step hands values to the steps after it by naming the files that hold them in ``outputs``:

.. code-block:: yaml

   - name: login
     run: tests/login.json              # writes build/session.json
     with: api-runner
     outputs:
       token:
         file: build/session.json
         key: data.token
         secret: true

   - name: load_test
     run: tests/load.json
     with: load-runner
     env:
       API_TOKEN: ${{ steps.login.token }}

.. list-table::
   :header-rows: 1
   :widths: 15 15 70

   * - Key
     - Required
     - Description
   * - ``file``
     - Yes
     - The file, relative to the working directory and inside it, at most 1 MiB of UTF-8 text.
   * - ``key``
     - No
     - Where the value is in a JSON file: names and list positions separated by dots, such as
       ``data.users.0.id``. It must lead to a text, a number, or ``true`` or ``false``. Without ``key`` the
       whole text of the file is the value, without the white space around it.
   * - ``secret``
     - No
     - ``true`` masks the value from then on as a secret is, and in what the run has written before.

- ``run``, ``run_folder``, ``parallel_run``, ``download_file``, ``unzip_zipfile`` and ``wait_for`` steps can
  have outputs. For a program, wait with ``wait_for`` for the file it writes and give that step the output.
- The files are read when the step has done its work. A file that is missing, or older than the run, or
  does not have the key, fails the step: a value of an earlier run is never used.
- The name of a step with outputs consists of letters, digits, ``_`` and ``-``, and does not start with a digit.
- Only steps after it can use an output. When the step failed or was left out by its tags, a step
  that needs the output fails; give a default, ``${{ steps.login.token || 'none' }}``, where it can do without.

Secrets
-------

Set the secret as an environment variable where TestPioneer is started, and refer to it with
``secrets``. In GitHub Actions:

.. code-block:: yaml

   - name: Run the workflow
     run: python -m test_pioneer run tests/test.yaml
     env:
       API_TOKEN: ${{ secrets.API_TOKEN }}

The value of every ``${{ secrets.NAME }}`` in the workflow, and of every ``password``, is shown as ``***`` in:

- the log file of ``pioneer_log`` and the run's ``execution.log``;
- the result, the consolidated reports and the manifest;
- the console output of the runners, and their ``stdout.log`` and ``stderr.log``;
- the text files in the artifact directory of a runner (``.json``, ``.html``, ``.xml``, ``.log``, ``.txt``,
  ``.csv``, ``.md``, ``.har``), including its own report and the files copied by ``artifacts``.

The value is found as plain text and as it is written in JSON, HTML and URLs. Masking is a safety
net and has limits. It does **not** cover:

- a value in another form, such as Base64 or a hash;
- a value, or a line of one, that is shorter than 4 characters; the run then adds a warning;
- screenshots, videos and archives;
- what a runner or program writes elsewhere: the original of a file that ``artifacts`` copies, and the
  files of ``redirect_stdout`` and ``redirect_stderr``;
- the message of an exception that ends TestPioneer itself;
- the output of a runner when no artifact directory could be created.

The log files of a sub-process are cleaned when it ends. If TestPioneer is killed before that, they
still hold what the runner printed.
