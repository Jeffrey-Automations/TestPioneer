"""Runners that other installed packages add.

A package declares one in its ``pyproject.toml``; the name is the ``with:`` tag and the value an
object with the interface of ``RunnerAdapter``, usually a ``ModuleRunner``:

.. code-block:: toml

   [project.entry-points."test_pioneer.runners"]
   my-runner = "my_package.test_pioneer_plugin:RUNNER"
"""
from __future__ import annotations

from collections.abc import Collection
from importlib.metadata import EntryPoint, entry_points

from test_pioneer.logging.loggin_instance import test_pioneer_logger
from test_pioneer.runner.adapter import RunnerAdapter

ENTRY_POINT_GROUP = "test_pioneer.runners"


def _load(entry: EntryPoint) -> RunnerAdapter:
    adapter = entry.load()
    if not isinstance(adapter, RunnerAdapter):
        raise TypeError(f"{entry.value} is not a RunnerAdapter")
    if adapter.name != entry.name:
        raise ValueError(f"{entry.value} is named {adapter.name!r}")
    return adapter


def load_plugin_runners(reserved: Collection[str]) -> dict[str, RunnerAdapter]:
    """Load the runners of the installed packages, by name.

    One that cannot be loaded, or whose name is ``reserved`` or taken, is logged and left out: a
    broken package must not stop the workflows that do not use it.
    """
    found: dict[str, RunnerAdapter] = {}
    for entry in entry_points(group=ENTRY_POINT_GROUP):
        if entry.name in reserved or entry.name in found:
            test_pioneer_logger.warning("Runner %s of %s is not used: the name is taken", entry.name, entry.value)
            continue
        try:
            found[entry.name] = _load(entry)
        except Exception as error:  # pylint: disable=broad-exception-caught  # it runs the package's own code
            test_pioneer_logger.warning("Runner %s could not be loaded: %r", entry.name, error)
    return found
