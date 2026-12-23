Variables, Secrets and Outputs
==============================

A workflow can take values from outside, so that one file works on every machine and holds no
passwords, and its steps can hand values to each other.

.. code-block:: yaml

   env:
     BASE_URL: "http://127.0.0.1:${{ env.PORT || '8080' }}"

   jobs:
     steps:
       - name: server_is_up
         wait_for:
           url: ${{ env.BASE_URL }}/health

       - name: load_test
         run: tests/load.json
         with: load-runner
         env:
           API_TOKEN: ${{ secrets.API_TOKEN }}

Expressions
-----------

.. list-table::
   :header-rows: 1
   :widths: 40 60

   * - Expression
     - Value
   * - ``${{ env.NAME }}``
     - The variable ``NAME``: from the ``env`` of the step, else that of the workflow, else the
       environment TestPioneer was started in.
   * - ``${{ secrets.NAME }}``
     - The variable ``NAME`` of the environment TestPioneer was started in. Its value is masked.
   * - ``${{ steps.STEP.OUTPUT }}``
     - A value that an earlier step has handed over. See :ref:`outputs`.
   * - ``${{ env.NAME || 'text' }}``
     - Any of the three with a default: the text when the value is not set or empty.

There are no other expressions: no operators, functions or conditions.

- An expression can stand in any text, more than once and next to other text. It cannot be used in
  ``name``, ``close_program``, ``include``, ``tags`` and ``matrix``, and not where a number, ``true`` or
  ``false``, or one of a fixed list of words is expected, such as ``timeout`` or ``with``.
- Variables and secrets are replaced before the first step runs. One that is not set and has no default
  stops the workflow there, so a run never fails halfway because of it. ``validate`` warns about it.
- The YAML is read first and the values are put in afterwards. Whatever a variable holds, it cannot add
  a step or a key, and an expression in it is not evaluated.
- Quote an expression inside ``[...]`` or ``{...}``: ``["${{ env.SCRIPT }}"]``.
- ``${NAME}`` and ``$NAME`` are ordinary text.

Environment Variables
---------------------

``env`` maps names to texts, numbers, ``true`` or ``false``. At the top level it applies to the whole
workflow; on a ``run``, ``run_folder``, ``parallel_run`` or ``open_program`` step to that step, where it
wins over the top level; on an ``include`` step to the included steps.

The variables are part of the environment of every runner and program the workflow starts. Whether a
runner's *script* can use them depends on the runner:

.. list-table::
   :header-rows: 1
   :widths: 40 60

   * - Runner
     - In a script
   * - ``load-runner``
     - ``${env.NAME}``
   * - ``web-runner``
     - ``${ENV.NAME}``
   * - ``api-runner``, ``file-runner``, ``gui-runner``
     - No placeholder for environment variables

.. _outputs:

Outputs of a Step
-----------------

A step hands values to the steps after it by naming the files that hold them:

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
     - Meaning
   * - ``file``
     - Yes
     - The file, inside the working directory, at most 1 MiB of UTF-8 text.
   * - ``key``
     - No
     - Where the value is in a JSON file: names and list positions separated by dots, such as
       ``data.users.0.id``. It must lead to a text, a number, or ``true`` or ``false``. Without ``key`` the
       whole text of the file is the value, without the white space around it.
   * - ``secret``
     - No
     - ``true`` masks the value from then on, and in what the run has written before.

- ``run``, ``run_folder``, ``parallel_run``, ``download_file``, ``unzip_zipfile`` and ``wait_for`` steps can
  have outputs. For a program, wait with ``wait_for`` for the file it writes and give that step the
  output.
- The files are read when the step has done its work. A file that is missing, that is older than the run
  or that does not have the key fails the step: a value of an earlier run is never used.
- The name of a step with outputs consists of letters, digits, ``_`` and ``-``, and does not start with a
  digit.
- Only steps after it can use an output; whether one declares it is checked before the first step. When
  that step failed or was left out by its tags, a step that needs the output fails, unless it has a
  default: ``${{ steps.login.token || 'none' }}``.

Secrets
-------

Set a secret as an environment variable where TestPioneer is started, and refer to it with
``secrets``. In GitHub Actions:

.. code-block:: yaml

   - name: Run the workflow
     run: python -m test_pioneer run tests/test.yaml
     env:
       API_TOKEN: ${{ secrets.API_TOKEN }}

The value of every ``${{ secrets.NAME }}`` in the workflow, and of every ``password``, is shown as
``***`` in:

- the log file of ``pioneer_log`` and the run's ``execution.log``;
- the result, the reports and the manifest;
- the console output of the runners, and their ``stdout.log`` and ``stderr.log``;
- the text files in the artifact directory of a runner (``.json``, ``.html``, ``.xml``, ``.log``, ``.txt``,
  ``.csv``, ``.md``, ``.har``), including its own report and the files that ``artifacts`` collects.

The value is found as plain text and as it is written in JSON, HTML and URLs.

.. warning::

   Masking is a safety net and has limits. It does **not** cover:

   - a value in another form, such as Base64 or a hash;
   - a value, or a line of one, that is shorter than 4 characters; the run then adds a warning;
   - screenshots, videos and archives;
   - what a runner or program writes elsewhere: the original of a file that ``artifacts`` copies, and
     the files of ``redirect_stdout`` and ``redirect_stderr``;
   - the message of an exception that ends TestPioneer itself;
   - the output of a runner when no artifact directory could be created.

   The log files of a sub-process are cleaned when it ends. If TestPioneer is killed before that, they
   still hold what the runner printed.
