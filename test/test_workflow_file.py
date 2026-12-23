"""Tests for included workflow files and for selecting steps by their tags."""
import json
from pathlib import Path

import pytest

from test_pioneer import RunOptions, execute_yaml, lint_yaml
from test_pioneer.cli import main
from test_pioneer.executor.workflow_file import plan_workflow
from test_pioneer.utils.exception.exceptions import YamlException
from test_pioneer.variables.expansion import expand_workflow


def _step(name: str, **fields: object) -> dict:
    return {"name": name, "wait": 0, **fields}


def _include(path: str, **fields: object) -> dict:
    return {"name": f"include {path}", "include": path, **fields}


def _workflow(*steps: dict, **top: object) -> str:
    return json.dumps({**top, "jobs": {"steps": list(steps)}})


def _write(path: str, *steps: dict, **top: object) -> None:
    Path(path).parent.mkdir(exist_ok=True)
    Path(path).write_text(_workflow(*steps, **top), encoding="utf-8")


def _names(text: str, **options: object) -> list:
    return [step["name"] for step in plan_workflow(text, "String", **options).data["jobs"]["steps"]]


class TestInclude:
    def test_the_steps_of_the_file_take_the_place_of_the_step(self):
        _write("shared/inner.yaml", _step("c"))
        _write("shared/outer.yaml", _step("b"), _include("shared/inner.yaml"), _step("d"), pioneer_log="not-used.log")
        result = execute_yaml(_workflow(_step("a"), _include("shared/outer.yaml"), _step("e")), "String",
                              RunOptions(report_formats=[]))
        assert [step.name for step in result.steps] == ["a", "b", "c", "d", "e"]
        assert not Path("not-used.log").exists()

    def test_settings_for_every_step_are_passed_on(self):
        _write("shared/a.yaml", _step("a"), _step("b", always_run=False, tags=["own"]))
        text = _workflow(_include("shared/a.yaml", always_run=True, tags=["shared"]))
        steps = plan_workflow(text, "String").data["jobs"]["steps"]
        assert [(step["always_run"], step["tags"]) for step in steps] == [(True, ["shared"]), (False, ["own"])]

    def test_the_nearest_env_wins_and_each_can_use_the_ones_outside_it(self):
        program = "${{ env.TOP }} ${{ env.FILE }} ${{ env.CALLER }} ${{ env.OWN }}"
        _write("shared/a.yaml",
               {"name": "a", "open_program": program, "env": {"OWN": "own of ${{ env.CALLER }}"}},
               env={"FILE": "file", "CALLER": "default"})
        text = _workflow(_include("shared/a.yaml", env={"CALLER": "caller of ${{ env.TOP }}"}), env={"TOP": "top"})
        (step,) = expand_workflow(plan_workflow(text, "String").data, {}).data["jobs"]["steps"]
        assert step["open_program"] == "top file caller of top own of caller of top"

    def test_a_file_is_included_once_at_most(self):
        _write("shared/a.yaml", _step("a"), _include("shared/b.yaml"))
        _write("shared/b.yaml", _step("b"), _include("main.yaml"))
        _write("main.yaml", _include("shared/a.yaml"))
        with pytest.raises(YamlException, match=r"main\.yaml is included more than once"):
            plan_workflow("main.yaml")

    @pytest.mark.parametrize(("path", "message"), [
        ("absent.yaml", "could not include absent.yaml"),
        ("${{ env.X }}", "without an expression"),
        (3, "must be the path of a workflow file"),
        ("list.yaml", "Not a dict"),
        ("empty.yaml", "it has no steps"),
        ("broken.yaml", "could not include broken.yaml"),
    ])
    def test_what_cannot_be_included_is_refused(self, path, message):
        Path("list.yaml").write_text("[1]", encoding="utf-8")
        Path("empty.yaml").write_text("jobs: {}", encoding="utf-8")
        Path("broken.yaml").write_text("jobs: [", encoding="utf-8")
        text = _workflow({"name": "x", "include": path})
        with pytest.raises(YamlException, match=message):
            plan_workflow(text, "String")


class TestTags:
    TEXT = _workflow(_step("setup"), _step("a", tags=["smoke"]), _step("b", tags=["slow", "api"]), _step("cleanup"))

    @pytest.mark.parametrize(("options", "names"), [
        ({}, ["setup", "a", "b", "cleanup"]),
        ({"tags": ["smoke"]}, ["setup", "a", "cleanup"]),
        ({"tags": ["smoke", "api"]}, ["setup", "a", "b", "cleanup"]),
        ({"skip_tags": ["slow"]}, ["setup", "a", "cleanup"]),
        ({"tags": ["api"], "skip_tags": ["slow"]}, ["setup", "cleanup"]),
    ])
    def test_steps_are_selected(self, options, names):
        assert _names(self.TEXT, **options) == names

    @pytest.mark.parametrize(("options", "message"), [
        ({"tags": ["smok"]}, "no step has the tag 'smok'; the tags of this workflow are: api, slow, smoke"),
        ({"tags": "smoke"}, "must be lists"),
    ])
    def test_a_tag_that_selects_nothing_is_refused(self, options, message):
        with pytest.raises(YamlException, match=message):
            plan_workflow(self.TEXT, "String", **options)

    def test_leaving_out_every_step_is_refused(self):
        text = _workflow(_step("a", tags=["x"]))
        with pytest.raises(YamlException, match="leave out every step"):
            plan_workflow(text, "String", skip_tags=["x"])

    @pytest.mark.parametrize("tags", ["smoke", [1], [""]])
    def test_tags_that_are_not_texts_are_refused(self, tags):
        text = _workflow(_step("a", tags=tags))
        with pytest.raises(YamlException, match="tags of step 'a' must be a list of texts"):
            plan_workflow(text, "String")

    def test_a_step_that_is_left_out_needs_no_variables(self, capsys):
        _write("main.yaml", _step("a"), {"name": "b", "open_url": "${{ secrets.NOT_SET_HERE }}", "tags": ["deploy"]})
        arguments = ["run", "main.yaml", "--skip_tags", "deploy", "--run_id", "r1", "--keep_artifacts", "always"]
        assert main(arguments) == 0
        assert "Run r1 passed" in capsys.readouterr().out
        log = Path("artifacts/r1/testpioneer/execution.log").read_text(encoding="utf-8")
        assert "Step 'b' is left out by its tags" in log

    def test_the_command_line_refuses_an_empty_list(self):
        with pytest.raises(SystemExit):
            main(["run", "main.yaml", "--tags", ","])


class TestLint:
    def test_an_included_file_is_checked_as_part_of_the_workflow(self):
        _write("shared/a.yaml", {"name": "server", "open_program": "x", "env": {"P": "${{ env.TOP }}"}},
               {"name": "b", "wait": -1}, {"name": "first", "wat": 1})
        text = _workflow(_step("first"), _include("shared/a.yaml"), {"name": "stop", "close_program": "server"},
                         env={"TOP": "1"})
        result = lint_yaml(text, yaml_type="String")
        found = {problem.code: problem for problem in result.diagnostics}
        assert set(found) == {"schema-minimum", "duplicate-step-name", "missing-action", "unknown-key"}
        assert found["duplicate-step-name"].message.startswith("shared/a.yaml:1:")
        assert "already used by jobs.steps[0]" in found["duplicate-step-name"].message
        assert {problem.path for problem in result.diagnostics} == {("jobs", "steps", 1, "include")}

    def test_a_missing_and_a_repeated_file(self):
        _write("main.yaml", _include("absent.yaml"), _include("main.yaml"))
        assert [problem.code for problem in lint_yaml("main.yaml").diagnostics] == ["missing-file", "repeated-include"]

    def test_tags_and_includes_take_no_expression(self):
        text = _workflow({"name": "a", "include": "${{ env.PATH }}"}, _step("b", tags=["${{ env.PATH }}"]))
        codes = [problem.code for problem in lint_yaml(text, yaml_type="String").diagnostics]
        assert codes == ["invalid-expression", "invalid-expression"]
