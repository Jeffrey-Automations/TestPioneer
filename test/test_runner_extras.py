"""The runner packages are optional: what the extras install, and what happens without a package."""
from __future__ import annotations

import sys
import tomllib
from pathlib import Path
from unittest.mock import patch

import pytest

from test_pioneer import execute_yaml
from test_pioneer.runner.registry import RUNNERS
from test_pioneer.utils.package.check import EXTRAS, not_installed

PROJECT = tomllib.loads((Path(__file__).resolve().parents[1] / "pyproject.toml").read_text(encoding="utf-8"))["project"]
DECLARED = PROJECT["optional-dependencies"]


def _module(requirement: str) -> str:
    return requirement.partition(">=")[0].replace("-", "_")


def _run(step: str):
    return execute_yaml(f"jobs:\n  steps:\n    - name: only\n{step}", yaml_type="String")


class TestExtras:
    def test_every_runner_has_an_extra_that_installs_its_package(self):
        declared = {_module(requirement): name for name, requirements in DECLARED.items() if name != "all"
                    for requirement in requirements}

        assert declared == dict(EXTRAS)

    def test_every_runner_package_is_known(self):
        assert {adapter.package for adapter in RUNNERS.values()} == set(EXTRAS)

    def test_all_is_every_extra_but_gui(self):
        others = [requirement for name, requirements in DECLARED.items() if name not in ("all", "gui")
                  for requirement in requirements]

        assert sorted(DECLARED["all"]) == sorted(others)

    def test_a_plain_installation_brings_the_same_runners_as_all(self):
        """Until version 1.0; a floor raised in one place only would differ here."""
        assert set(DECLARED["all"]) <= set(PROJECT["dependencies"])


class TestMissingPackage:
    @pytest.mark.parametrize("step, needed_by, package", [
        ("      run: a.json\n      with: load-runner\n", "load-runner", "je_load_density"),
        ("      run: a.json\n      with: api-runner\n      isolated: true\n", "api-runner", "je_api_testka"),
        ("      parallel_run: {runners: [web-runner], scripts: [a.json]}\n", "web-runner", "je_web_runner"),
        ("      download_file: https://example.com/a\n      file_path: a\n", "download_file", "automation_file"),
        ("      unzip_zipfile: true\n      zip_file_path: a.zip\n", "unzip_zipfile", "automation_file"),
    ])
    def test_the_step_fails_and_names_the_extra(self, tmp_path, step, needed_by, package):
        (tmp_path / "a.json").write_text("[]", encoding="utf-8")

        with patch.dict(sys.modules, {package: None}):
            result = _run(step)

        assert result.status.value != "passed"
        assert not_installed(needed_by, package) in result.steps[0].message

    def test_a_package_outside_testpioneer_gets_no_hint(self):
        assert not_installed("my-runner", "my_package") == (
            "'my-runner' needs the 'my_package' package, which is not installed here.")


class TestRecorder:
    def test_a_workflow_without_a_recording_does_not_import_the_recorder(self):
        with patch("test_pioneer.executor.pioneer_executor.is_installed") as installed:
            result = _run("      wait: 0\n")

        assert result.status.value == "passed"
        installed.assert_not_called()

    def test_a_recording_that_cannot_be_made_is_logged(self, tmp_path):
        workflow = "recording_path: video\nkeep_artifacts: always\njobs:\n  steps:\n    - name: only\n      wait: 0\n"

        with patch("test_pioneer.executor.pioneer_executor.is_installed", return_value=False):
            result = execute_yaml(workflow, yaml_type="String")

        log = (tmp_path / result.artifact_dir / "testpioneer" / "execution.log").read_text(encoding="utf-8")
        assert "'recording_path' needs the 'je_auto_control' package" in log
