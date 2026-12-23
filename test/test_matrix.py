"""``matrix``: one step, run once per combination of its variables."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from test_pioneer import RunOptions, execute_yaml
from test_pioneer.executor.matrix import MAX_COMBINATIONS, expand_matrix
from test_pioneer.executor.workflow_file import plan_workflow
from test_pioneer.utils.exception.exceptions import YamlException
from test_pioneer.validation import lint_yaml
from test_pioneer.variables.expansion import expand_workflow

STEP = {"name": "web", "run": "tests/${{ env.BROWSER }}.json", "with": "web-runner"}


def _text(*steps: dict, **settings) -> str:
    return json.dumps({**settings, "jobs": {"steps": list(steps)}})


def _expanded(*steps: dict, **settings) -> list[dict]:
    plan = plan_workflow(_text(*steps, **settings), "String")
    return expand_workflow(plan.data, {}).data["jobs"]["steps"]


def _codes(text: str) -> list[str]:
    return [item.code for item in lint_yaml(text, "String").diagnostics if item.severity.value == "error"]


class TestExpansion:
    def test_each_combination_is_a_step(self):
        steps = _expanded({**STEP, "matrix": {"BROWSER": ["chrome", "firefox"], "WIDTH": [360, 1920]}})

        assert [step["name"] for step in steps] == [
            "web (chrome, 360)", "web (chrome, 1920)", "web (firefox, 360)", "web (firefox, 1920)"]
        assert steps[1]["env"] == {"BROWSER": "chrome", "WIDTH": "1920"}
        assert steps[2]["run"] == "tests/firefox.json"
        assert not any("matrix" in step for step in steps)

    def test_the_env_of_the_step_can_use_the_variables(self):
        (step,) = _expanded({**STEP, "matrix": {"BROWSER": ["chrome"]}, "env": {"URL": "/${{ env.BROWSER }}"}})

        assert step["env"] == {"BROWSER": "chrome", "URL": "/chrome"}

    def test_the_matrix_goes_before_the_env_of_the_workflow(self):
        (step,) = _expanded({**STEP, "matrix": {"BROWSER": ["chrome"]}}, env={"BROWSER": "edge"})

        assert step["env"]["BROWSER"] == "chrome"

    def test_the_other_fields_apply_to_each_combination(self):
        steps = _expanded({**STEP, "matrix": {"BROWSER": ["a", "b"]}, "retry": 1, "continue_on_error": True})

        assert [(step["retry"], step["continue_on_error"]) for step in steps] == [(1, True)] * 2

    def test_a_step_without_a_matrix_is_left_alone(self):
        assert expand_matrix([STEP, "no step"]) == [STEP, "no step"]

    def test_true_and_false_are_written_as_in_yaml(self):
        assert [step["name"] for step in expand_matrix([{**STEP, "matrix": {"HEADLESS": [True, False]}}])] == [
            "web (true)", "web (false)"]

    def test_a_matrix_in_an_included_file_is_spelled_out(self):
        Path("part.yml").write_text(_text({**STEP, "matrix": {"BROWSER": ["a", "b"]}}), encoding="utf-8")

        assert [step["name"] for step in _expanded({"name": "part", "include": "part.yml"})] == ["web (a)", "web (b)"]


def test_every_combination_runs_and_is_reported():
    Path("a.txt").write_text("", encoding="utf-8")
    step = {"name": "file", "wait_for": {"file": "${{ env.FILE }}"}, "timeout": 1, "continue_on_error": True,
            "matrix": {"FILE": ["absent.txt", "a.txt"]}}

    result = execute_yaml(_text(step), "String", RunOptions(report_formats=[]))

    assert [(item.name, item.status.value) for item in result.steps] == [
        ("file (absent.txt)", "failed"), ("file (a.txt)", "passed")]


class TestRefused:
    @pytest.mark.parametrize("fields, message", [
        ({"matrix": {}}, "it must be a mapping"),
        ({"matrix": ["a"]}, "it must be a mapping"),
        ({"matrix": {"A": "b"}}, "A needs a list of values"),
        ({"matrix": {"A": []}}, "A needs a list of values"),
        ({"matrix": {"A": [None]}}, "the value of A must be a text"),
        ({"matrix": {"A-B": ["c"]}}, "is not a variable name"),
        ({"matrix": {"A": [1, "1"]}}, "A has the same value twice"),
        ({"matrix": {"A": ["${{ env.B }}"]}}, "an expression cannot be used here"),
        ({"matrix": {"A": ["b"]}, "env": {"A": "c"}}, "A is set in env as well"),
        ({"matrix": {"A": ["b"]}, "outputs": {"c": {"file": "d"}}}, "cannot have outputs"),
        ({"matrix": {"A": list(range(20)), "B": list(range(20))}}, f"at most {MAX_COMBINATIONS} are possible"),
    ])
    def test_before_anything_runs_and_by_validate(self, fields, message):
        step = {**STEP, "run": "a.json", **fields}

        with pytest.raises(YamlException, match=message):
            expand_matrix([step])
        assert set(_codes(_text(step))) & {"invalid-matrix", "schema-type", "schema-min-items", "invalid-expression"}


class TestLint:
    def test_the_variables_of_the_matrix_are_known(self):
        found = lint_yaml(_text({**STEP, "matrix": {"BROWSER": ["a"]}, "env": {"B": "${{ env.BROWSER }}"}}), "String")

        assert [item.code for item in found.diagnostics if item.code == "undefined-variable"] == []

    def test_a_matrix_on_a_step_that_cannot_have_one_is_reported(self):
        found = lint_yaml(_text({"name": "a", "wait": 1, "matrix": {"A": ["b"]}}), "String")

        assert [item.code for item in found.diagnostics] == ["unused-field"]
