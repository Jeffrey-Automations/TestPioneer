"""``outputs``: values that a step hands to the steps after it."""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

import pytest

from test_pioneer import RunOptions, execute_yaml
from test_pioneer.runner import registry
from test_pioneer.runner.adapter import ModuleRunner
from test_pioneer.utils.exception.exceptions import YamlException
from test_pioneer.validation import lint_yaml

# Writes the files its script names, then prints the script's text and its TOKEN variable.
WRITER = '''
import json, os, sys
from pathlib import Path
plan = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
for name, text in plan.get("write", {}).items():
    Path(name).write_text(text, encoding="utf-8")
print("said:", plan.get("say"), "token:", os.environ.get("TOKEN"), flush=True)
sys.exit(plan.get("exit", 0))
'''
KEEP = RunOptions(run_id="r1", keep_artifacts="always")
SECRET = "tok-4711-abcdef"  # nosec B105  # made up


@pytest.fixture(autouse=True)
def writer(tmp_path_factory, monkeypatch):
    """Register ``writer`` and put its package on the import path."""
    package = tmp_path_factory.mktemp("packages") / "writer"
    package.mkdir()
    (package / "__init__.py").write_text("", encoding="utf-8")
    (package / "__main__.py").write_text(WRITER, encoding="utf-8")
    monkeypatch.setenv("PYTHONPATH", str(package.parent))
    monkeypatch.syspath_prepend(package.parent)
    monkeypatch.setattr(registry, "RUNNERS", {**registry.RUNNERS, "writer": ModuleRunner("writer", "writer")})


def _step(name: str, plan: dict | None = None, **fields) -> dict:
    Path(f"{name}.json").write_text(json.dumps(plan or {}), encoding="utf-8")
    return {"name": name, "run": f"{name}.json", "with": "writer", "isolated": True, **fields}


def _login(content: str, **output) -> dict:
    return _step("login", {"write": {"session.json": content}},
                 outputs={"token": {"file": "session.json", **output}})


def _use(expression: str = "${{ steps.login.token }}") -> dict:
    return _step("use", env={"TOKEN": expression})


def _text(*steps: dict, **settings) -> str:
    return json.dumps({**settings, "jobs": {"steps": list(steps)}})


def _run(*steps: dict):
    return execute_yaml(_text(*steps), "String", KEEP)


def _printed(result, index: int = -1) -> str:
    return Path(result.artifact_dir, result.runners[index].artifact_dir, "stdout.log").read_text(encoding="utf-8")


class TestValues:
    def test_a_later_step_gets_the_value(self):
        result = _run(_login(" abc \n"), _use())

        assert result.status.value == "passed"
        assert "token: abc" in _printed(result)

    @pytest.mark.parametrize("key, value", [
        ("data.users.1.id", "7"), ("data.ratio", "1.10"), ("data.ok", "true"), ("data.name", "Jo"),
    ])
    def test_a_key_picks_a_value_out_of_json(self, key, value):
        document = '{"data": {"users": [{"id": 3}, {"id": 7}], "ratio": 1.10, "ok": true, "name": "Jo"}}'

        assert f"token: {value}" in _printed(_run(_login(document, key=key), _use()))

    def test_the_value_can_be_part_of_a_text_and_of_another_variable(self):
        use = {**_step("use"), "run": "${{ env.TOKEN }}.json", "env": {"TOKEN": "u${{ steps.login.token }}"}}

        result = _run(_login("se"), use)

        assert result.runners[1].script == "use.json"
        assert "token: use" in _printed(result)

    def test_a_value_that_looks_like_an_expression_is_left_alone(self):
        assert "token: ${{ env.PATH }}" in _printed(_run(_login("${{ env.PATH }}"), _use()))

    def test_an_action_can_use_the_value_too(self):
        wait = {"name": "wait", "wait_for": {"file": "${{ steps.login.token }}"}, "timeout": 5}

        assert _run(_login("session.json"), wait).status.value == "passed"

    def test_the_text_after_the_bars_replaces_an_empty_value(self):
        assert "token: none" in _printed(_run(_login(""), _use("${{ steps.login.token || 'none' }}")))


class TestMissingValues:
    @pytest.mark.parametrize("content, output, reason", [
        ('{"a": 1}', {"key": "b"}, "session.json: it has no 'b'"),
        ('{"a": null}', {"key": "a"}, "session.json: 'a' is not a text, a number, or true or false"),
        ("text", {"key": "a"}, "session.json: Expecting value"),
    ])
    def test_a_value_that_is_not_in_the_file_fails_the_step(self, content, output, reason):
        result = _run(_login(content, **output), _use())

        assert [step.status.value for step in result.steps] == ["failed", "cancelled"]
        assert reason in result.steps[0].message

    def test_a_file_that_was_not_written_fails_the_step(self):
        result = _run(_step("login", outputs={"token": {"file": "session.json"}}))

        assert "session.json: the file does not exist" in result.steps[0].message

    def test_a_file_of_an_earlier_run_is_not_used(self):
        Path("session.json").write_text("old", encoding="utf-8")
        os.utime("session.json", (time.time() - 60, time.time() - 60))

        result = _run(_step("login", outputs={"token": {"file": "session.json"}}))

        assert "session.json: the file is older than this run" in result.steps[0].message

    def test_a_step_that_needs_the_output_of_a_failed_one_fails(self):
        broken = {"name": "login", "run": "absent.json", "with": "file-runner", "continue_on_error": True,
                  "outputs": {"token": {"file": "session.json"}}}

        result = _run(broken, _use())

        assert result.steps[1].message == "step 'login' has given no output 'token'"

    def test_a_clean_up_step_can_do_without(self):
        broken = {"name": "login", "run": "absent.json", "with": "file-runner", "continue_on_error": True,
                  "outputs": {"token": {"file": "session.json"}}}

        assert "token: none" in _printed(_run(broken, _use("${{ steps.login.token || 'none' }}")))


class TestSecrets:
    def test_a_secret_output_is_masked_everywhere(self, capfd):
        login = _step("login", {"write": {"session.json": SECRET}, "say": SECRET},
                      outputs={"token": {"file": "session.json", "secret": True}})

        result = _run(login, _use())

        assert result.status.value == "passed"
        written = [path for folder in ("artifacts", "report") for path in Path(folder).rglob("*") if path.is_file()]
        assert len(written) > 3
        assert not [str(path) for path in written if SECRET in path.read_text(encoding="utf-8")]
        assert "token: ***" in _printed(result)

    def test_the_next_run_does_not_mask_it(self):
        _run(_login(SECRET, secret=True))

        result = execute_yaml(_text(_step("say", {"say": SECRET})), "String",
                              RunOptions(run_id="r2", keep_artifacts="always"))
        assert SECRET in _printed(result)


class TestRefusedBeforeAnythingRuns:
    @pytest.mark.parametrize("steps, message", [
        ([_use], "no step before this one has the name 'login'"),
        ([_use, lambda: _login("a")], "no step before this one has the name 'login'"),
        ([lambda: _login("a"), lambda: _use("${{ steps.login.tokn }}")], "declares no output 'tokn'"),
        ([lambda: _step("log in", outputs={"a": {"file": "a"}})], "needs a name of letters, digits, _ and -"),
        ([lambda: _step("login", outputs={"a b": {"file": "a"}})], "'a b' is not an output name"),
        ([lambda: _step("login", outputs={"a": {}})], "output a needs 'file'"),
        ([lambda: _step("login", outputs={"a": {"file": "../a"}})], "it leaves the working directory"),
        ([lambda: _step("login", outputs={"a": {"file": "a", "kye": "b"}})], "unknown key 'kye'"),
        ([lambda: _step("login", outputs=["a"])], "must be a mapping"),
    ])
    def test_the_workflow_does_not_start(self, steps, message):
        written = [step() for step in steps]

        with pytest.raises(YamlException, match=message):
            _run(*written)
        assert not Path("session.json").exists()

    def test_the_env_of_the_workflow_cannot_use_an_output(self):
        text = _text(_login("a"), env={"A": "${{ steps.login.token }}"})

        with pytest.raises(YamlException, match="can only be used in a step"):
            execute_yaml(text, "String")


class TestLint:
    def _codes(self, text: str) -> list[tuple[str, str]]:
        return [(item.code, item.severity.value) for item in lint_yaml(text, "String").diagnostics]

    def test_a_workflow_that_uses_its_outputs_is_clean(self):
        assert self._codes(_text(_login("a", key="b", secret=True), _use())) == []

    def test_an_output_that_no_earlier_step_has_is_a_warning(self):
        assert self._codes(_text(_use(), _login("a"))) == [("undefined-output", "warning")]

    def test_an_output_that_cannot_be_read_is_an_error(self):
        assert self._codes(_text(_step("login", outputs={"a": {"file": "/a"}}))) == [("invalid-output", "error")]

    def test_a_missing_file_is_reported_by_the_schema(self):
        assert ("schema-required", "error") in self._codes(_text(_step("login", outputs={"a": {}})))

    def test_an_output_outside_a_step_is_an_error(self):
        assert self._codes(_text(_login("a"), report_path="${{ steps.login.token }}")) == [
            ("invalid-expression", "error")]

    def test_the_outputs_of_an_included_file_are_known(self):
        Path("login.yml").write_text(_text(_login("a")), encoding="utf-8")

        assert self._codes(_text({"name": "first", "include": "login.yml"}, _use())) == []
