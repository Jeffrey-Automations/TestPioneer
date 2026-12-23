"""Tests for runners that installed packages add, with a real package on the import path."""
import json
import logging
from pathlib import Path

import pytest

from test_pioneer import RunOptions, execute_yaml, get_yaml_schema, lint_yaml
from test_pioneer.runner.registry import RUNNER_NAMES, RUNNERS, find_runner, plugin_runners, runner_names

PLUGIN = '''
from test_pioneer.runner.adapter import ModuleRunner
RUNNER = ModuleRunner("demo-runner", "demo_runner")
OTHER_NAME = ModuleRunner("another-name", "demo_runner")
NOT_A_RUNNER = object()
API = ModuleRunner("api-runner", "demo_runner")
'''
MAIN = "import json, sys\nsys.exit(json.load(open(sys.argv[2], encoding='utf-8'))['exit'])\n"
ENTRY_POINTS = """\
[test_pioneer.runners]
demo-runner = demo_runner.plugin:RUNNER
api-runner = demo_runner.plugin:API
wrong-name = demo_runner.plugin:OTHER_NAME
wrong-type = demo_runner.plugin:NOT_A_RUNNER
broken = demo_runner.absent:RUNNER
"""


@pytest.fixture(autouse=True)
def demo_package(tmp_path_factory, monkeypatch):
    """Install a package that adds ``demo-runner`` for the length of a test."""
    site = tmp_path_factory.mktemp("site")
    metadata = site / "demo_runner-1.0.dist-info"
    files = {
        site / "demo_runner" / "__init__.py": "", site / "demo_runner" / "plugin.py": PLUGIN,
        site / "demo_runner" / "__main__.py": MAIN, metadata / "entry_points.txt": ENTRY_POINTS,
        metadata / "METADATA": "Metadata-Version: 2.1\nName: demo-runner\nVersion: 1.0\n",
    }
    for path, text in files.items():
        path.parent.mkdir(exist_ok=True)
        path.write_text(text, encoding="utf-8")
    monkeypatch.setenv("PYTHONPATH", str(site))
    monkeypatch.syspath_prepend(str(site))
    plugin_runners.cache_clear()
    yield
    plugin_runners.cache_clear()


def test_only_the_usable_runners_are_added(caplog):
    with caplog.at_level(logging.WARNING, logger="TestPioneer"):
        assert list(plugin_runners()) == ["demo-runner"]
    assert runner_names() == (*RUNNER_NAMES, "demo-runner")
    assert find_runner("api-runner") is RUNNERS["api-runner"]
    refused = " ".join(caplog.messages)
    assert [name for name in ("api-runner", "wrong-name", "wrong-type", "broken") if name not in refused] == []


@pytest.mark.parametrize("action", [
    {"run": "pass.json", "with": "demo-runner"},
    {"parallel_run": {"runners": ["demo-runner", "demo-runner"], "scripts": ["pass.json", "fail.json"]}},
])
def test_a_workflow_can_use_it(action):
    for name, code in (("pass.json", 0), ("fail.json", 1)):
        Path(name).write_text(json.dumps({"exit": code}), encoding="utf-8")
    text = json.dumps({"jobs": {"steps": [{"name": "a", **action}]}})
    result = execute_yaml(text, "String", RunOptions(report_formats=[]))
    # An exit code means that it ran as a sub-process.
    assert [runner.exit_code for runner in result.runners] == [0, 1][:len(result.runners)]
    assert lint_yaml(text, yaml_type="String").diagnostics == ()


def test_the_schema_of_this_environment_lists_it():
    assert get_yaml_schema()["$defs"]["runner"]["enum"][-1] == "demo-runner"
