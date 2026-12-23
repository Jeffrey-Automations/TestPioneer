"""Tests for test_pioneer.project.create_template_structure"""
import pytest

from test_pioneer import execute_yaml, lint_yaml
from test_pioneer.models.result import Status
from test_pioneer.project.create_template_structure import create_dir, create_template, create_template_dir
from test_pioneer.utils.exception.exceptions import ProjectException
from test_pioneer.validation import LintOptions


class TestCreateDir:
    def test_create_new_directory(self, tmp_path):
        new_dir = tmp_path / "test_dir"
        create_dir(str(new_dir))
        assert new_dir.is_dir()

    def test_create_nested_directory(self, tmp_path):
        new_dir = tmp_path / "a" / "b" / "c"
        create_dir(str(new_dir))
        assert new_dir.is_dir()

    def test_create_existing_directory(self, tmp_path):
        existing = tmp_path / "existing"
        existing.mkdir()
        create_dir(str(existing))  # Should not raise
        assert existing.is_dir()


class TestCreateTemplate:
    def test_create_template_file(self, tmp_path):
        parent = ".TestPioneer"
        template_dir = tmp_path / parent
        template_dir.mkdir()

        create_template(parent, str(tmp_path))

        template_file = template_dir / f"{parent}.yml"
        assert template_file.is_file()
        content = template_file.read_text(encoding="utf-8")
        assert "jobs:" in content

    def test_create_template_dir_not_exists(self, tmp_path):
        # Should do nothing if directory doesn't exist
        create_template("nonexistent", str(tmp_path))


class TestCreateTemplateDir:
    def test_full_workflow(self, tmp_path):
        create_template_dir(project_path=str(tmp_path), parent_name=".TestProject")

        project_dir = tmp_path / ".TestProject"
        assert project_dir.is_dir()

        template_file = project_dir / ".TestProject.yml"
        assert template_file.is_file()


class TestStarterWorkflow:
    """What a new user gets has to work as it is, with the core dependencies only."""

    def test_it_validates_without_a_warning(self, tmp_path, monkeypatch):
        monkeypatch.setattr("test_pioneer.validation.linter.is_installed", lambda package: package != "je_auto_control")
        create_template_dir()
        result = lint_yaml(".TestPioneer/.TestPioneer.yml", options=LintOptions(base_dir=tmp_path))
        assert result.diagnostics == ()

    def test_it_runs_and_passes(self, tmp_path):
        pytest.importorskip("automation_file")  # reason: the runner the starter workflow uses
        create_template_dir(parent_name="starter")
        result = execute_yaml("starter/starter.yml")
        assert result.status is Status.PASSED
        assert (tmp_path / "starter" / "output" / "hello.txt").is_file()


class TestCreateTemplateErrors:
    def test_write_failure_is_a_project_exception_with_its_cause(self, tmp_path):
        parent = ".TestPioneer"
        (tmp_path / parent).mkdir()
        (tmp_path / parent / f"{parent}.yml").mkdir()  # a directory where the file should go
        with pytest.raises(ProjectException) as caught:
            create_template(parent, str(tmp_path))
        assert isinstance(caught.value.__cause__, OSError)  # nosec B101
