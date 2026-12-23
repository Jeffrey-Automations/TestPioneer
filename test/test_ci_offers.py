"""What this repository offers to the CI of others: the GitHub Action and the pre-commit hook."""
from __future__ import annotations

import shlex
from pathlib import Path

import pytest
import yaml

from test_pioneer.cli import build_parser

ROOT = Path(__file__).resolve().parents[1]
ACTION = yaml.safe_load((ROOT / "action.yml").read_text(encoding="utf-8"))
STEPS = ACTION["runs"]["steps"]


def test_no_input_is_put_into_the_text_of_a_script():
    """``${{ inputs.x }}`` in a script would run whatever the input holds."""
    assert [step["name"] for step in STEPS if "${{" in step["run"]] == []


def test_every_input_is_used_and_described():
    text = (ROOT / "action.yml").read_text(encoding="utf-8")

    assert [name for name, value in ACTION["inputs"].items()
            if f"inputs.{name} " not in text.replace("}}", " ") or not value["description"]] == []


@pytest.mark.parametrize("command", ["validate", "run"])
def test_the_action_calls_the_command_line_as_it_is(command):
    script = next(step["run"] for step in STEPS if f"test_pioneer {command}" in step["run"])
    call = script[script.index(f"test_pioneer {command}"):].replace("\\\n", " ")
    arguments = [word for word in shlex.split(call)[1:] if word != "${more[@]}"]

    assert build_parser().parse_args(arguments).files == ["${files[@]}"]


def test_the_hook_calls_validate():
    (hook,) = yaml.safe_load((ROOT / ".pre-commit-hooks.yaml").read_text(encoding="utf-8"))
    *module, command = hook["entry"].split()

    assert module == ["python", "-m", "test_pioneer"]
    assert build_parser().parse_args([command, "flow.yml"]).command == "validate"
