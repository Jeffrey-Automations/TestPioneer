Continuous Integration
======================

``run`` exits with status 1 when a run did not pass, so any CI system can use it. The examples here are
for GitHub Actions.

The GitHub Action
-----------------

The action of this repository installs TestPioneer, validates the workflows, runs them and shows the
summary on the page of the job:

.. code-block:: yaml

   name: tests
   on: [push, pull_request]
   jobs:
     test:
       runs-on: ubuntu-latest
       steps:
         - uses: actions/checkout@v7
         - uses: actions/setup-python@v7
           with:
             python-version: "3.12"
         - uses: Jeffrey-Automations/TestPioneer@main    # better: a tag or a commit
           with:
             workflows: tests/*.yaml
             extras: api,load
         - name: Keep the report and the artifacts
           if: always()
           uses: actions/upload-artifact@v7
           with:
             name: testpioneer
             path: |
               report/
               artifacts/

.. list-table::
   :header-rows: 1
   :widths: 18 16 66

   * - Input
     - Default
     - Meaning
   * - ``workflows``
     - Required
     - Workflow files or patterns, one per line, relative to the working directory.
   * - ``extras``
     - ``all``
     - The runners to install (:doc:`installation`).
   * - ``validate``
     - ``true``
     - Check the workflows first; a problem stops the action.
   * - ``report_path``
     - ``report``
     - Directory of the reports. All four formats are written.
   * - ``args``
     - None
     - More options for ``run``, separated by spaces, such as ``--tags smoke``.

It installs the version of TestPioneer that ``uses`` names, not the newest one on PyPI.

Without the Action
------------------

.. code-block:: yaml

   - run: pip install "test_pioneer[api,load]"
   - name: Validate the workflow
     run: python -m test_pioneer validate tests/test.yaml
   - name: Run the workflow
     run: python -m test_pioneer run tests/test.yaml --report_formats json,html,junit,markdown
   - name: Show the summary
     if: always()
     run: cat report/testpioneer-summary.md >> "$GITHUB_STEP_SUMMARY"

``validate`` fails the job in seconds when the workflow is wrong, and ``run`` fails it when a test fails.
On another CI system, publish ``report/testpioneer-junit.xml`` as the test result.

Secrets
-------

A workflow refers to a secret with ``${{ secrets.NAME }}`` and finds it in the environment. The CI job puts it
there; the two notations look the same, but GitHub replaces the one in the job and TestPioneer the one in
the workflow file:

.. code-block:: yaml

   - uses: Jeffrey-Automations/TestPioneer@main
     env:
       API_TOKEN: ${{ secrets.API_TOKEN }}
     with:
       workflows: tests/*.yaml

The value is masked in what TestPioneer writes, within limits (:doc:`variables`).

.. _ci-history:

Comparing with Earlier Runs
---------------------------

Keep the JSON report of each run in the cache, and compare the newest one with them:

.. code-block:: yaml

   - uses: actions/cache/restore@v6
     with:
       path: history
       key: testpioneer-history-${{ github.run_id }}-${{ github.run_attempt }}
       restore-keys: testpioneer-history-
   - name: Run the workflow
     run: python -m test_pioneer run tests/test.yaml
   - name: Compare with the runs before
     if: always()
     run: |
       mkdir -p history
       cp report/testpioneer-report.json "history/$GITHUB_RUN_ID-$GITHUB_RUN_ATTEMPT.json"
       python -m test_pioneer compare history/*.json --format markdown >> "$GITHUB_STEP_SUMMARY"
   - uses: actions/cache/save@v6
     if: always()                              # a failed run is part of the history
     with:
       path: history
       key: testpioneer-history-${{ github.run_id }}-${{ github.run_attempt }}

The job page then names new failures, flaky tests and slower steps (:ref:`comparing-runs`). To let the job
fail only for new failures, add ``continue-on-error: true`` to the run and ``--fail_on_new`` to the comparison.

Before Each Commit
------------------

With `pre-commit <https://pre-commit.com>`_, workflows are checked before they are committed:

.. code-block:: yaml

   repos:
     - repo: https://github.com/Jeffrey-Automations/TestPioneer
       rev: main                                        # better: a tag or a commit
       hooks:
         - id: testpioneer-validate
           files: ^tests/.*\.yaml$                      # which files are workflows

GUI Tests
---------

``gui-runner`` and screen recording need a display. On a Linux machine without one, start the run with a
virtual display, ``xvfb-run python -m test_pioneer run tests/gui.yaml``, or use the image in :doc:`docker`.
