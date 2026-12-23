"""Describe the steps of a workflow without running them, for ``run --dry_run``."""
from __future__ import annotations

from collections.abc import Mapping

from test_pioneer.executor.workflow_file import WorkflowPlan
from test_pioneer.schema.spec import ACTION_KEYS
from test_pioneer.utils.exception.exceptions import YamlException

_MAX_TARGET = 100


def _target(step: Mapping[str, object], action: str) -> str:
    """Say what a step works on. Expressions stay as they are written, so no value is shown."""
    value = step.get("zip_file_path") if action == "unzip_zipfile" else step.get(action)
    if isinstance(value, dict):
        scripts = value.get("scripts")
        value = ", ".join(map(str, scripts)) if isinstance(scripts, list) \
            else ", ".join(f"{key} {item}" for key, item in value.items())
    text = " ".join(str(value).split())
    return text if len(text) <= _MAX_TARGET else text[:_MAX_TARGET] + "..."


def describe_steps(plan: WorkflowPlan) -> list[str]:
    """Return one line per step that would run and one for those that the tags leave out.

    Raises ``YamlException`` for a workflow without steps and for one the executor would refuse
    because of a step's name or action.
    """
    jobs = plan.data.get("jobs")
    steps = jobs.get("steps") if isinstance(jobs, dict) else None
    if not isinstance(steps, list) or not steps:
        raise YamlException("the workflow has no steps")
    names: set[str] = set()
    lines: list[str] = []
    for number, step in enumerate(steps, start=1):
        action = next((key for key in ACTION_KEYS if key in step), None) if isinstance(step, dict) else None
        name = str(step.get("name") or "") if isinstance(step, dict) else ""
        if action is None or not name or name in names:
            raise YamlException(f"step {number} needs an action and a name that no other step has")
        names.add(name)
        lines.append(f"{number}. {name}: {action} {_target(step, action)}")
    if plan.left_out:
        lines.append(f"Left out by tags: {', '.join(plan.left_out)}")
    return lines
