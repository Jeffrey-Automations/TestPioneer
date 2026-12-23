"""``scripts/stable_release.py`` numbers the ``test_pioneer`` releases that ``publish.yml`` makes from ``main``."""
from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "stable_release.py"
WORKFLOW = REPO_ROOT / ".github" / "workflows" / "publish.yml"


def _load_script() -> ModuleType:
    """Import ``scripts/stable_release.py``, which is not part of an importable package."""
    spec = importlib.util.spec_from_file_location("stable_release", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


stable_release = _load_script()


@pytest.mark.parametrize("current, tags, expected", [
    ("0.1.43", ["v0.1.42", "v0.1.43"], "0.1.44"),
    ("0.1.42", ["v0.1.42", "v0.1.43"], "0.1.44"),
    ("1.0.0", ["v0.1.43", "v0.1.44"], "1.0.0"),
    ("1.0.0", ["v0.1.44", "v1.0.0"], "1.0.1"),
])
def test_a_version_without_a_tag_is_released_and_otherwise_the_next_patch(current, tags, expected):
    assert stable_release.version_to_release(f'name = "x"\nversion = "{current}"\n', tags) == expected


@pytest.mark.parametrize("project, tags, message", [
    ('version = "1.0.0"\n', [], "no tags"),
    ('version = "1.0"\n', ["v0.1.43"], "X.Y.Z"),
])
def test_without_tags_or_a_full_version_nothing_is_released(project, tags, message):
    with pytest.raises(SystemExit, match=message):
        stable_release.version_to_release(project, tags)


def test_main_changes_only_the_version_and_tells_the_workflow(tmp_path, monkeypatch):
    project = (REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    old = stable_release.VERSION_LINE.search(project).group(0)
    (tmp_path / "pyproject.toml").write_text(project.replace(old, 'version = "0.1.43"', 1), encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("GITHUB_OUTPUT", str(tmp_path / "output"))

    status = stable_release.main(["v0.1.43"])

    assert status == 0
    assert (tmp_path / "output").read_text(encoding="utf-8") == "new_version=0.1.44\n"
    assert (tmp_path / "pyproject.toml").read_text(encoding="utf-8") == project.replace(old, 'version = "0.1.44"', 1)


def test_the_workflow_hands_over_the_tags_and_commits_only_a_changed_version():
    workflow = WORKFLOW.read_text(encoding="utf-8")

    assert "git tag --list 'v*' | python scripts/stable_release.py" in workflow
    assert "fetch-depth: 0" in workflow, "without it the checkout has no tags"
    assert "git diff --cached --quiet || git commit" in workflow
