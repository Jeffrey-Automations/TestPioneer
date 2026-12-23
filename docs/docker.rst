Docker
======

The repository has two Dockerfiles. Both build an Ubuntu 24.04 image with Python 3.11 that runs as the
user ``pioneer``, not as root.

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - File
     - For
   * - ``Dockerfile_NonGUI``
     - API, load and web tests that need no display
   * - ``Dockerfile_GUI``
     - The same, with Xvfb, Google Chrome with ChromeDriver, the GUI libraries and ``je_auto_control``

.. code-block:: bash

   docker build -f Dockerfile_NonGUI -t testpioneer-nongui .
   docker build -f Dockerfile_GUI -t testpioneer-gui .

Running Your Workflows
----------------------

Mount the project and start in it, since the paths of a workflow are relative to that directory:

.. code-block:: bash

   docker run --rm -v "$(pwd):/work" -w /work testpioneer-nongui \
     python3.11 -m test_pioneer run tests/test.yaml

For GUI tests, start the virtual display first:

.. code-block:: bash

   docker run --rm -v "$(pwd):/work" -w /work -e DISPLAY=:99 testpioneer-gui \
     sh -c "Xvfb :99 -screen 0 1920x1080x24 >/dev/null 2>&1 & exec python3.11 -m test_pioneer run tests/gui.yaml"

The container ends with the exit status of the run. The reports and artifacts are in the mounted project;
the user ``pioneer`` must be allowed to write there.

Checking an Image
-----------------

Each Dockerfile has a stage ``selftest`` that adds a sample (``docker_non_gui_test/`` or
``docker_gui_test/``) and runs it:

.. code-block:: bash

   docker build -f Dockerfile_NonGUI --target selftest -t testpioneer-nongui-selftest .
   docker run --rm testpioneer-nongui-selftest

   docker build -f Dockerfile_GUI --target selftest -t testpioneer-gui-selftest .
   docker run --rm testpioneer-gui-selftest
