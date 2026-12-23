"""Read a workflow and decide which steps it has.

Included files are spliced in, tags select steps, and a ``matrix`` makes several steps of one.

All of this happens before a variable is looked up and before anything runs, so a step that is
left out needs neither its variables nor its secrets.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from test_pioneer.executor.matrix import expand_matrix
from test_pioneer.schema.spec import COMMON_FIELDS, INCLUDE
from test_pioneer.utils.exception.exceptions import WrongInputException, YamlException
from test_pioneer.variables.expansion import EnvLayers, env_layers
from test_pioneer.variables.expressions import has_expression


@dataclass(frozen=True)
class WorkflowPlan:
    """A workflow with the steps that will run, and the names of those its tags left out."""

    data: dict[str, object]
    left_out: list[str] = field(default_factory=list)


def read_workflow(stream: str, yaml_type: str = "File") -> dict[str, object]:
    """Parse a workflow from a file, or from YAML text when ``yaml_type`` is ``"String"``."""
    if yaml_type == "File":
        # Reading the file that the caller names is what this function is for, so the path is not
        # confined to a directory. The content is parsed with the safe loader and never echoed.
        data = yaml.safe_load(Path(stream).read_text(encoding="utf-8"))  # NOSONAR
    elif yaml_type == "String":
        data = yaml.safe_load(stream=stream)
    else:
        raise WrongInputException("Wrong input: " + repr(stream))
    if not isinstance(data, dict):
        raise YamlException(f"Not a dict: got {type(data).__name__}")
    return data


def _steps_of(data: Mapping[str, object]) -> list[object] | None:
    jobs = data.get("jobs")
    steps = jobs.get("steps") if isinstance(jobs, dict) else None
    return steps if isinstance(steps, list) else None


class _Includes:  # pylint: disable=too-few-public-methods  # one entry point over shared state
    """Replaces ``include`` steps by the steps of the files they name.

    A file is included once at most: its step names would be duplicates the second time. That
    also ends a chain of files that include each other.
    """

    def __init__(self, workflow: Path | None) -> None:
        self._seen = {workflow} if workflow is not None else set()

    def splice(self, steps: Sequence[object]) -> list[object]:
        """Return ``steps`` with every ``include`` step replaced."""
        result: list[object] = []
        for step in steps:
            if isinstance(step, dict) and INCLUDE in step:
                result += self._included(step)
            else:
                result.append(step)
        return result

    def _included(self, include: Mapping[str, object]) -> list[object]:
        path = include[INCLUDE]
        if not isinstance(path, str) or not path or has_expression(path):
            raise YamlException(f"include of step {include.get('name')!r} must be the path of a workflow file, "
                                f"without an expression, got: {path!r}")
        target = Path(path).resolve()
        if target in self._seen:
            raise YamlException(f"{path} is included more than once")
        self._seen.add(target)
        try:
            data = read_workflow(path)
        except (OSError, UnicodeDecodeError, yaml.YAMLError, YamlException) as error:
            raise YamlException(f"could not include {path}: {error}") from error
        steps = _steps_of(data)
        if not steps:
            raise YamlException(f"could not include {path}: it has no steps")
        # A setting that every step takes is passed on to the included steps that do not have it.
        common = {key: include[key] for key in COMMON_FIELDS if key in include}
        outer = (data.get("env"), include.get("env"))
        return [{**common, **step, "env": EnvLayers((*outer, *env_layers(step)))} if isinstance(step, dict) else step
                for step in self.splice(steps)]


def _tags_of(step: object) -> set[str]:
    if not isinstance(step, dict):
        return set()
    tags = step.get("tags", [])
    if not isinstance(tags, list) or any(not isinstance(tag, str) or not tag for tag in tags):
        raise YamlException(f"tags of step {step.get('name')!r} must be a list of texts, got: {tags!r}")
    return set(tags)


def _check_tags(asked: set[str], known: set[str]) -> None:
    """Refuse a tag that no step has: a typing mistake would look like a run that passed."""
    unknown = sorted(asked - known)
    if unknown:
        tags_used = ", ".join(sorted(known)) or "none"
        raise YamlException(f"no step has the tag {unknown[0]!r}; the tags of this workflow are: {tags_used}")


def _select(steps: Sequence[object], tags: Sequence[str], skip_tags: Sequence[str]) -> tuple[list[object], list[str]]:
    """Split the steps into those that run and the names of the others.

    A step without tags always runs. One with tags runs when it has one of ``tags``, if any are
    given, and none of ``skip_tags``.
    """
    if isinstance(tags, str) or isinstance(skip_tags, str):
        raise YamlException("tags and skip_tags must be lists of texts")
    tagged = [(step, _tags_of(step)) for step in steps]
    known = set().union(*(own for _step, own in tagged))
    # Without --tags every tag is wanted.
    wanted, unwanted = set(tags) or known, set(skip_tags)
    _check_tags(wanted | unwanted, known)
    selected: list[object] = []
    left_out: list[str] = []
    for step, own in tagged:
        if isinstance(step, dict) and own and (own & unwanted or not own & wanted):
            left_out.append(str(step.get("name")))
        else:
            selected.append(step)
    if left_out and not selected:
        raise YamlException("the tags leave out every step")
    return selected, left_out


def plan_workflow(stream: str, yaml_type: str = "File", tags: Sequence[str] = (),
                  skip_tags: Sequence[str] = ()) -> WorkflowPlan:
    """Read a workflow, splice in the files it includes, leave out steps by their tags, spell out each matrix.

    Raises ``YamlException`` for a file that cannot be included and for a tag that no step has. A
    workflow without a list of steps is returned as it is, for the executor to refuse.
    """
    data = read_workflow(stream, yaml_type)
    jobs, steps = data.get("jobs"), _steps_of(data)
    if steps is None or not isinstance(jobs, dict):
        return WorkflowPlan(data)
    included = _Includes(Path(stream).resolve() if yaml_type == "File" else None).splice(steps)
    selected, left_out = _select(included, tags, skip_tags)
    return WorkflowPlan({**data, "jobs": {**jobs, "steps": expand_matrix(selected)}}, left_out)
