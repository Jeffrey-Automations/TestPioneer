"""Tests for variables and secrets: expansion, ``env:`` and what is masked."""
import json
import logging
import os
import sys
from pathlib import Path

import pytest

from test_pioneer import RunOptions, execute_yaml, lint_yaml
from test_pioneer.artifacts.capture import LogEcho
from test_pioneer.models.result import CaseResult, RunnerResult, RunResult, Status, StepResult
from test_pioneer.runner import registry
from test_pioneer.runner.adapter import ModuleRunner
from test_pioneer.utils.exception.exceptions import YamlException
from test_pioneer.variables.expansion import expand_workflow
from test_pioneer.variables.secrets import SecretMask, mask, mask_result, masked

# Not a credential: the value the tests look for in every output.
HIDDEN = "s3cr3t-<value>/1"
FAKE_RUNNER = '''
import json, os, sys
from pathlib import Path
print("token is", os.environ["TOKEN"], flush=True)
print("mode is", os.environ.get("MODE"), flush=True)
Path(os.environ["TEST_PIONEER_ARTIFACT_DIR"], "seen.json").write_text(json.dumps(os.environ["TOKEN"]))
sys.exit(1)
'''


@pytest.fixture
def fake_runner(tmp_path_factory, monkeypatch):
    """Register ``fake-runner``, which prints its environment and fails."""
    package = tmp_path_factory.mktemp("packages") / "fake_runner"
    package.mkdir()
    (package / "__init__.py").write_text("", encoding="utf-8")
    (package / "__main__.py").write_text(FAKE_RUNNER, encoding="utf-8")
    monkeypatch.setenv("PYTHONPATH", str(package.parent))
    monkeypatch.syspath_prepend(str(package.parent))
    monkeypatch.setattr(registry, "RUNNERS", {
        **registry.RUNNERS, "fake-runner": ModuleRunner("fake-runner", "fake_runner")})
    Path("case.json").write_text("[]", encoding="utf-8")


def _steps(*steps: dict, **top: object) -> dict:
    return {**top, "jobs": {"steps": list(steps)}}


def _expand(data: dict, **environ: str) -> dict:
    return expand_workflow(data, environ).data


class TestExpansion:
    @pytest.mark.parametrize(("text", "expected"), [
        ("${{ env.HOST }}", "example.com"),
        ("https://${{env.HOST}}/${{ env.PAGE || 'index' }}", "https://example.com/index"),
        ("${{ env.EMPTY || 'filled' }}", "filled"),
        ("${{ env.EMPTY }}", ""),
        ("$HOME ${HOME} {{ x }}", "$HOME ${HOME} {{ x }}"),
    ])
    def test_expressions_in_a_text(self, text, expected):
        data = _expand(_steps({"name": "a", "open_url": text}), HOST="example.com", EMPTY="")
        assert data["jobs"]["steps"][0]["open_url"] == expected

    def test_a_value_is_inserted_as_it_is(self):
        tricky = "x\n    - name: injected ${{ env.OTHER }}"
        data = _expand(_steps({"name": "a", "open_url": "${{ env.TRICKY }}"}), TRICKY=tricky)
        assert data["jobs"]["steps"] == [{"name": "a", "open_url": tricky}]

    def test_the_nearest_env_wins(self):
        step = {"name": "a", "open_program": "${{ env.A }} ${{ env.B }} ${{ env.C }}", "env": {"A": "step"}}
        data = _expand(_steps(step, env={"A": "top", "B": "top"}), A="os", B="os", C="os")
        assert data["jobs"]["steps"][0]["open_program"] == "step top os"

    def test_env_reaches_the_steps_that_start_something(self):
        steps = [{"name": "a", "open_program": "x", "env": {"PORT": 80, "DEBUG": True}}, {"name": "b", "wait": 1}]
        data = _expand(_steps(*steps, env={"BASE": "http://${{ env.HOST }}"}), HOST="h")
        assert data["jobs"]["steps"][0]["env"] == {"BASE": "http://h", "PORT": "80", "DEBUG": "true"}
        assert "env" not in data["jobs"]["steps"][1]

    def test_lists_mappings_and_aliases_are_expanded(self):
        shared = ["${{ env.X }}"]
        shared.append(shared)
        data = _expand(_steps({"name": "a", "parallel_run": {"scripts": shared, "runners": shared}}), X="1")
        block = data["jobs"]["steps"][0]["parallel_run"]
        assert block["scripts"] is block["runners"]
        assert block["scripts"][0] == "1"
        assert block["scripts"][1] is block["scripts"]

    @pytest.mark.parametrize(("step", "message"), [
        ({"open_url": "${{ env.ABSENT }}"}, r"jobs\.steps\[0\]\.open_url: the environment variable ABSENT is not set"),
        ({"open_url": "${{ secrets.ABSENT }}"}, "the environment variable ABSENT is not set"),
        ({"open_url": "${{ github.sha }}"}, "unsupported expression"),
        ({"open_url": "${{ env.A"}, "does not end with"),
        ({"close_program": "${{ env.A }}"}, "an expression cannot be used here"),
        ({"open_program": "x", "env": ["A"]}, "must be a mapping"),
        ({"open_program": "x", "env": {"A-B": "1"}}, "is not a variable name"),
        ({"open_program": "x", "env": {"A": [HIDDEN]}}, "the value of A must be a text"),
    ])
    def test_what_cannot_be_expanded_is_refused(self, step, message):
        with pytest.raises(YamlException, match=message) as caught:
            _expand(_steps({"name": "a", **step}), A="1")
        assert HIDDEN not in str(caught.value)

    def test_nothing_runs_when_a_variable_is_missing(self):
        steps = [{"name": "a", "open_program": "no-such-program"}, {"name": "b", "open_url": "${{ env.NOT_SET_HERE }}"}]
        with pytest.raises(YamlException, match="NOT_SET_HERE"):
            execute_yaml(json.dumps(_steps(*steps)), "String")
        assert not Path("artifacts").exists()

    @pytest.mark.parametrize("data", [{}, {"jobs": None}, {"jobs": {"steps": "x"}}, {"jobs": {"steps": ["x"]}}])
    def test_another_shape_is_left_for_the_executor(self, data):
        assert _expand(data) == data

    def test_the_secrets_are_those_that_were_used(self):
        steps = [{"name": "a", "open_url": "${{ secrets.USED }}"},
                 {"name": "b", "unzip_zipfile": True, "zip_file_path": "a.zip", "password": "literal"}]
        expanded = expand_workflow(_steps(*steps), {"USED": "one", "OTHER": "two"})
        assert expanded.secrets == ["one", "literal"]


class TestMask:
    def test_every_form_of_a_secret_is_replaced(self):
        secret = 'a"b\\c/d é&'
        shown = SecretMask([secret])
        for form in (secret, json.dumps(secret), repr(secret), "a%22b%5Cc%2Fd%20%C3%A9%26", "a&quot;b\\c/d é&amp;"):
            assert "***" in shown.text(form)
            assert "d" not in shown.text(form)
        assert shown.data(f"x {secret} y".encode()) == b"x *** y"

    def test_the_longest_secret_goes_first(self):
        assert SecretMask(["token", "token-long"]).text("token-long token") == "*** ***"

    def test_the_lines_of_a_secret_are_hidden_one_by_one(self):
        secrets = SecretMask(["first-line\nab\nlast-line"])
        assert secrets.incomplete
        assert secrets.text("last-line ab first-line") == "*** ab ***"

    def test_it_ends_with_the_block_and_adds_to_an_outer_one(self):
        with masked(["outer"]):
            with masked(["inner"]):
                assert mask("outer inner") == "*** ***"
            assert mask("outer inner") == "*** inner"
        assert mask("outer") == "outer"

    def test_only_text_files_are_rewritten(self, tmp_path):
        text, picture = tmp_path / "a.log", tmp_path / "a.png"
        for path in (text, picture):
            path.write_bytes(b"\xff token")
            SecretMask(["token"]).file(path)
        assert (text.read_bytes(), picture.read_bytes()) == (b"\xff ***", b"\xff token")

    def test_a_result_is_masked(self):
        runner = RunnerResult("r", "token.json", "s", Status.FAILED, message="token",
                              cases=[CaseResult("get token", Status.FAILED, "token")])
        result = RunResult("id", message="token", warnings=["token"], runners=[runner],
                           steps=[StepResult("s", "run", Status.FAILED, message="token")])
        with masked(["token"]):
            mask_result(result)
        assert "token" not in json.dumps(result.to_dict())

    def test_the_echo_never_shows_half_a_secret(self, tmp_path, capsys):
        log = tmp_path / "stdout.log"
        log.write_bytes(b"")
        with masked([HIDDEN]), log.open("ab") as writer:
            echo = LogEcho(log, sys.stdout)
            for part in (f"start {HIDDEN[:5]}", f"{HIDDEN[5:]} end\nrest {HIDDEN}"):
                writer.write(part.encode())
                writer.flush()
                echo.pump()
            echo.close()
        assert capsys.readouterr().out == "start *** end\nrest ***"


class TestRun:
    @pytest.mark.parametrize("extra", [{"isolated": True}, {}])
    def test_a_secret_reaches_the_runner_and_nothing_else(self, fake_runner, monkeypatch, capfd, extra):
        monkeypatch.setenv("API_TOKEN", HIDDEN)
        action = {"run": "case.json", "with": "fake-runner"} if extra else \
            {"parallel_run": {"runners": ["fake-runner"], "scripts": ["case.json"]}}
        if not extra:
            monkeypatch.setitem(_base_commands(), "fake-runner", "fake_runner")
        workflow = _steps({"name": "api", **action, **extra, "env": {"MODE": "step"}},
                          {"name": "web", "open_program": f"no-such-program {HIDDEN}", "continue_on_error": True},
                          env={"TOKEN": "${{ secrets.API_TOKEN }}", "MODE": "top"}, pioneer_log="pioneer.log")
        result = execute_yaml(json.dumps(workflow), "String", RunOptions(run_id="r1", report_formats=["json", "html"]))
        (runner,) = result.runners
        output = Path("artifacts/r1", runner.artifact_dir, "stdout.log").read_text(encoding="utf-8").split("\n")
        assert [line.rstrip("\r") for line in output[:2]] == ["token is ***", "mode is step"]
        assert "token is ***" in capfd.readouterr().out
        written = [path for path in Path().rglob("*") if path.is_file()]
        assert {"seen.json", "execution.log", "manifest.json", "pioneer.log", "testpioneer-report.html"} <= {
            path.name for path in written}
        assert [path for path in written if HIDDEN[:6].encode() in path.read_bytes()] == []

    def test_the_variables_of_an_in_process_runner_are_put_back(self, monkeypatch):
        seen = {}
        monkeypatch.setattr("test_pioneer.executor.run.executor_run.select_with_runner",
                            lambda *_args, **_kwargs: (True, lambda _content: seen.update(os.environ)))
        monkeypatch.setenv("KEPT", "before")
        monkeypatch.delenv("ADDED", raising=False)
        Path("case.json").write_text("[]", encoding="utf-8")
        step = {"name": "a", "run": "case.json", "with": "api-runner", "env": {"KEPT": "during", "ADDED": 1}}
        execute_yaml(json.dumps(_steps(step)), "String", RunOptions(report_formats=[]))
        assert (seen["KEPT"], seen["ADDED"]) == ("during", "1")
        assert os.environ["KEPT"] == "before"
        assert "ADDED" not in os.environ

    def test_a_program_gets_its_variables(self):
        code = "import os, pathlib; pathlib.Path('seen.txt').write_text(os.environ['GREETING'])"
        step = {"name": "a", "open_program": f'{Path(sys.executable).as_posix()} show.py', "env": {"GREETING": "hi"}}
        Path("show.py").write_text(code, encoding="utf-8")
        ready = {"name": "b", "wait_for": {"file": "seen.txt"}, "timeout": 30}
        assert execute_yaml(json.dumps(_steps(step, ready, {"name": "c", "close_program": "a"})), "String",
                            RunOptions(report_formats=[])).status is Status.PASSED

    def test_a_short_secret_is_a_warning(self, monkeypatch):
        monkeypatch.setenv("PIN", "123")
        step = {"name": "a", "wait": 0, "env": {"X": "${{ secrets.PIN }}"}}
        result = execute_yaml(json.dumps(_steps(step)), "String", RunOptions(report_formats=[]))
        assert result.warnings == ["a secret, or a line of one, is shorter than 4 characters and is not masked"]

    def test_the_logger_hides_arguments_too(self, caplog):
        logger = logging.getLogger("TestPioneer")
        with masked(["token"]), caplog.at_level(logging.DEBUG, logger="TestPioneer"):
            logger.debug("value: %s", "token")
        assert caplog.messages == ["value: ***"]


def _base_commands() -> dict:
    from test_pioneer.executor.run import parallel_run
    return parallel_run._BASE_RUNNER_COMMANDS


@pytest.mark.parametrize(("body", "codes"), [
    ("open_url: ${{ env.PATH }}", []),
    ("open_url: ${{ env.NOT_SET_HERE }}", ["undefined-variable"]),
    ("open_url: ${{ env.NOT_SET_HERE || 'x' }}", []),
    ("open_url: ${{ env.SHARED }}", []),
    ("open_url: ${{ secrets.SHARED }}", ["undefined-variable"]),
    ("open_url: ${{ steps.a }}", ["invalid-expression"]),
    ("close_program: ${{ env.PATH }}", ["unknown-program", "invalid-expression"]),
    ("run_folder: ${{ env.PATH }}\n      with: api-runner", []),
    ("wait_for: {url: '${{ env.PATH }}/x'}", []),
    ("wait: 1\n      env: {A: b}", ["unused-field"]),
    ("open_program: x\n      env: {A-B: c}", ["invalid-env"]),
    ("open_program: x\n      env: {A: [c]}", ["invalid-env"]),
    ("open_program: x\n      env: [A]", ["schema-type"]),
    ("unzip_zipfile: true\n      zip_file_path: a.zip\n      password: abcd", ["plain-text-secret"]),
    ("unzip_zipfile: true\n      zip_file_path: a.zip\n      password: ${{ secrets.PATH }}", []),
])
def test_validate_checks_variables(body, codes):
    text = f"env: {{SHARED: x}}\njobs:\n  steps:\n    - name: a\n      {body}\n"
    result = lint_yaml(text, yaml_type="String")
    assert sorted(problem.code for problem in result.diagnostics) == sorted(codes)
