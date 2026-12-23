TestPioneer
===========

TestPioneer runs automated tests from one YAML file: API, web, load, GUI and file scripts, one after
the other or side by side, together with the servers and files they need. Every run ends with one
report and an exit status that a CI job can use.

.. code-block:: yaml

   jobs:
     steps:
       - name: start_server
         open_program: python server.py

       - name: server_is_up
         wait_for:
           url: http://127.0.0.1:8080/health

       - name: api_and_load
         parallel_run:
           runners: ["api-runner", "load-runner"]
           scripts: ["tests/api.json", "tests/load.json"]

       - name: stop_server
         close_program: start_server
         always_run: true

.. code-block:: bash

   python -m test_pioneer run tests/test.yaml

Where to Go
-----------

.. list-table::
   :widths: 45 55

   * - Try it with a complete example
     - :doc:`getting-started`
   * - Look up a key of a workflow
     - :doc:`yaml-configuration`, :doc:`step-types`, :doc:`step-settings`
   * - Decide what happens after a failure, set time limits, try again
     - :doc:`step-settings`
   * - Keep passwords and addresses out of the file
     - :doc:`variables`
   * - Find out why a run failed
     - :doc:`reports`, :doc:`artifacts`
   * - Run it in GitHub Actions or before each commit
     - :doc:`continuous-integration`
   * - Something does not work
     - :doc:`troubleshooting`
   * - Move from an earlier version
     - :doc:`migration`

.. toctree::
   :maxdepth: 2
   :caption: First steps
   :hidden:

   installation
   getting-started

.. toctree::
   :maxdepth: 2
   :caption: Writing workflows
   :hidden:

   yaml-configuration
   step-types
   step-settings
   variables
   runners

.. toctree::
   :maxdepth: 2
   :caption: Running and checking
   :hidden:

   command-line
   validation
   reports
   artifacts
   continuous-integration
   docker

.. toctree::
   :maxdepth: 2
   :caption: Reference
   :hidden:

   api-reference
   troubleshooting
   migration
   changelog
