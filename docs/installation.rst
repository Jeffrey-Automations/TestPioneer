Installation
============

TestPioneer needs Python 3.11 or newer. It runs on Windows, macOS and Linux; Python 3.11 to 3.14 are
tested.

.. code-block:: bash

   pip install "test_pioneer[all]"

That is the engine with the API, web, load and file runners. To install less, or GUI automation as
well, name the extras you need:

.. code-block:: bash

   pip install "test_pioneer[web,api]"    # only these two runners
   pip install "test_pioneer[all,gui]"    # GUI automation and screen recording too

.. list-table::
   :header-rows: 1
   :widths: 15 30 55

   * - Extra
     - Package
     - Needed for
   * - ``api``
     - ``je_api_testka``
     - ``api-runner``
   * - ``web``
     - ``je_web_runner``
     - ``web-runner``
   * - ``load``
     - ``je_load_density``
     - ``load-runner``
   * - ``file``
     - ``automation-file``
     - ``file-runner``, and the steps ``download_file`` and ``unzip_zipfile``
   * - ``gui``
     - ``je_auto_control``
     - ``gui-runner``, and screen recording with ``recording_path``
   * - ``all``
     - The first four
     - Everything but the GUI

.. note::

   ``pip install test_pioneer`` without an extra installs the engine and no runner. That is enough to
   check workflows, to compare runs, and for steps such as ``open_program`` and ``wait_for``. The four
   runners bring about 70 packages along, which such a machine has no use for. Versions before 1.0
   always brought them (:doc:`migration`).

A step imports only the runner it uses. When its package is missing, ``validate`` warns, and the step
fails; both name the extra to install.

GUI Automation
--------------

``gui-runner`` and screen recording need a display. On a machine without one, such as a CI server,
use a virtual display (``Xvfb``); the image described in :doc:`docker` has it.

Is It Working?
--------------

.. code-block:: bash

   python -m test_pioneer init
   python -m test_pioneer run .TestPioneer/.TestPioneer.yml

The first command creates a small workflow that uses the file runner, the second runs it.
Continue with :doc:`getting-started`.
