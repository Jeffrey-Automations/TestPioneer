"""The workflow examples in the documentation are valid, and what the pages point at exists."""
import re
import textwrap
from pathlib import Path

import pytest

from test_pioneer import lint_yaml
from test_pioneer.schema.definition import ACTIONS, COMMON_FIELDS, STEP_FIELDS, TOP_LEVEL_FIELDS
from test_pioneer.validation import LintOptions

DOCS = Path(__file__).resolve().parents[1] / "docs"
PAGES = sorted(DOCS.glob("*.rst"))
README = DOCS.parent / "README.md"
_YAML_BLOCK = {
    ".rst": re.compile(r"^\.\. code-block:: yaml\n\n((?:(?:   .*)?\n)+)", re.MULTILINE),
    ".md": re.compile(r"^```yaml\n(.*?)^```$", re.MULTILINE | re.DOTALL),
}
# Examples for GitHub Actions and pre-commit are YAML too, and one example shows mistakes.
_OTHER_YAML = ("uses:", "runs-on:", "repos:", "python -m", "with: api-runer")
# The machine that runs this test has neither the scripts and variables of the examples nor every runner.
_ABOUT_THE_MACHINE = {"missing-file", "undefined-variable", "runner-not-installed"}


def _workflow(block: str) -> str:
    """Complete an example to a workflow: a page often shows one step, or only the settings."""
    text = textwrap.dedent(block)
    if text.startswith("- name:"):
        return "jobs:\n  steps:\n" + textwrap.indent(text, "    ")
    if not re.search(r"^jobs:", text, re.MULTILINE):
        return text + "\njobs:\n  steps:\n    - name: pause\n      wait: 1\n"
    return text


def _examples() -> list[object]:
    return [pytest.param(_workflow(block), id=f"{page.stem}-{number}")
            for page in (*PAGES, README)
            for number, block in enumerate(_YAML_BLOCK[page.suffix].findall(page.read_text(encoding="utf-8")), start=1)
            if not any(mark in block for mark in _OTHER_YAML)]


@pytest.mark.parametrize("workflow", _examples())
def test_an_example_is_a_valid_workflow(workflow):
    found = lint_yaml(workflow, "String", LintOptions(check_files=False)).diagnostics
    # An example of one step can close a program that a step outside the example opened.
    ignored = _ABOUT_THE_MACHINE | (set() if "open_program" in workflow else {"unknown-program"})
    assert [f"{item.line}: {item.message}" for item in found if item.code not in ignored] == []


def test_the_pages_have_examples():
    assert len(_examples()) >= 25


def test_every_key_of_a_workflow_is_documented():
    pages = "".join((DOCS / name).read_text(encoding="utf-8")
                    for name in ("yaml-configuration.rst", "step-types.rst", "step-settings.rst", "variables.rst"))
    keys = {action.key for action in ACTIONS} | set(COMMON_FIELDS) | set(STEP_FIELDS) | set(TOP_LEVEL_FIELDS)
    assert {key for key in keys if f"``{key}``" not in pages and f"`{key}`_" not in pages} == set()


def test_every_page_is_in_the_index():
    index = (DOCS / "index.rst").read_text(encoding="utf-8")
    assert {page.stem for page in PAGES if not re.search(rf"^   {page.stem}$", index, re.MULTILINE)} == {"index"}
