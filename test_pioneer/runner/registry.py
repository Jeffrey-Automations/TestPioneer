"""The runners a workflow can name, and the adapter behind each one.

The JSON Schema, the linter and ``parallel_run`` all read this table, so a runner is declared once.
Installed packages can add runners to it (``test_pioneer.runner.plugins``).
"""
from __future__ import annotations

from collections.abc import Mapping
from functools import lru_cache
from types import MappingProxyType

from test_pioneer.report.readers import ACTION_REPORT, API_REPORT, LOAD_REPORT
from test_pioneer.runner.adapter import ModuleRunner, RunnerAdapter
from test_pioneer.runner.plugins import load_plugin_runners

GUI_RUNNER = "gui-runner"

RUNNERS: Mapping[str, RunnerAdapter] = MappingProxyType({
    runner.name: runner for runner in (
        ModuleRunner(GUI_RUNNER, "je_auto_control", optional=True, report=ACTION_REPORT),
        ModuleRunner("web-runner", "je_web_runner", report=ACTION_REPORT),
        ModuleRunner("api-runner", "je_api_testka", report=API_REPORT),
        ModuleRunner("load-runner", "je_load_density", report=LOAD_REPORT),
        # FileAutomation has no report generator.
        ModuleRunner("file-runner", "automation_file"),
    )
})
RUNNER_NAMES: tuple[str, ...] = tuple(RUNNERS)


@lru_cache(maxsize=1)
def plugin_runners() -> Mapping[str, RunnerAdapter]:
    """Return the runners that installed packages add, looked up once per process."""
    return MappingProxyType(load_plugin_runners(RUNNERS))


def runner_names() -> tuple[str, ...]:
    """Return every runner tag a workflow can use here, the built-in ones first."""
    return (*RUNNERS, *plugin_runners())


def find_runner(name: str) -> RunnerAdapter | None:
    """Return the adapter of a runner tag, or ``None`` for a tag that is not registered."""
    return RUNNERS.get(name) or plugin_runners().get(name)
