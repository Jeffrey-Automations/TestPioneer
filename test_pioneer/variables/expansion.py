"""Put the values of variables into a parsed workflow, before anything of it runs.

The YAML is parsed first and only the texts in it are expanded, so a value can never add a key, a
step or a line to the workflow, whatever it holds.
"""
from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass, field

from test_pioneer.models.diagnostic import YamlPath, format_path
from test_pioneer.schema.spec import ACTIONS
from test_pioneer.utils.exception.exceptions import YamlException
from test_pioneer.variables.expressions import SECRETS, VARIABLE_NAME, Reference, expand, has_expression

# Names, by which steps refer to each other and to the programs they open.
# ``include`` and ``tags`` decide which steps there are, before a variable is looked up.
LITERAL_KEYS: tuple[str, ...] = ("name", "close_program", "include", "tags")
# The steps that start something which can read an environment.
ENV_ACTIONS: tuple[str, ...] = tuple(action.key for action in ACTIONS if "env" in action.fields)


class EnvLayers(tuple[object, ...]):
    """The ``env`` mappings that apply to an included step, outermost first."""


def env_layers(step: Mapping[str, object]) -> tuple[object, ...]:
    """Return the ``env`` mappings of a step: its own, after those of the files that include it."""
    env = step.get("env")
    return env if isinstance(env, EnvLayers) else (env,)


def holds_expression(value: object) -> bool:
    """True when a text, or a text in a list, holds an expression."""
    return any(has_expression(item) for item in value) if isinstance(value, list) else has_expression(value)


def variable_name(name: str) -> str:
    """Return the name as the operating system compares it: Windows ignores case."""
    return name.upper() if os.name == "nt" else name


def env_problem(name: object, value: object) -> str | None:
    """Say what is wrong with one entry of an ``env`` mapping. The value is never quoted."""
    if not isinstance(name, str) or VARIABLE_NAME.fullmatch(name) is None:
        return f"{name!r} is not a variable name; use letters, digits and _"
    if not isinstance(value, (str, int, float)):
        return f"the value of {name} must be a text, a number, or true or false; quote it"
    if isinstance(value, str) and "\0" in value:
        return f"the value of {name} contains a null character"
    return None


def step_environment(step: Mapping[str, object]) -> dict[str, str]:
    """Return the variables that a step adds to the environment of what it starts."""
    block = step.get("env")
    return {str(name): str(value) for name, value in block.items()} if isinstance(block, Mapping) else {}


@dataclass
class ExpandedWorkflow:
    """A workflow without expressions, and the secret values that were put into it."""

    data: dict[str, object]
    secrets: list[str] = field(default_factory=list)


class _Expander:
    """Expands the texts below one node with one set of variables."""

    def __init__(self, environ: Mapping[str, str], variables: Mapping[str, str], secrets: list[str]) -> None:
        self._environ = environ
        self._variables = variables
        self._secrets = secrets
        # Aliased nodes are shared: each is expanded once, or nested aliases would grow without
        # bound, and one that contains itself would never end.
        self._done: dict[int, object] = {}

    def _resolve(self, reference: Reference) -> str:
        secret = reference.scope == SECRETS
        value = (self._environ if secret else self._variables).get(variable_name(reference.name))
        if value and secret:
            self._secrets.append(value)
        if not value and reference.default is not None:
            return reference.default
        if value is None:
            raise YamlException(f"the environment variable {reference.name} is not set")
        return value

    def text(self, value: str, path: YamlPath) -> str:
        """Expand one text; an error names where it is."""
        try:
            return expand(value, self._resolve)
        except YamlException as error:
            raise YamlException(f"{format_path(path)}: {error}") from error

    def value(self, node: object, path: YamlPath) -> object:
        """Return a copy of ``node`` with every text in it expanded."""
        if isinstance(node, str):
            return self.text(node, path)
        if id(node) in self._done:
            return self._done[id(node)]
        if isinstance(node, dict):
            mapping: dict[object, object] = {}
            self._done[id(node)] = mapping
            for key, item in node.items():
                mapping[key] = self.value(item, path + (str(key),))
            return mapping
        if isinstance(node, list):
            items: list[object] = []
            self._done[id(node)] = items
            for index, item in enumerate(node):
                items.append(self.value(item, path + (index,)))
            return items
        return node

    def environment(self, block: object, path: YamlPath) -> dict[str, str]:
        """Return an ``env`` mapping as texts."""
        if block is None:
            return {}
        if not isinstance(block, dict):
            raise YamlException(f"{format_path(path)} must be a mapping of names to values")
        result: dict[str, str] = {}
        for name, value in block.items():
            problem = env_problem(name, value)
            if problem is not None:
                raise YamlException(f"{format_path(path)}: {problem}")
            text = str(value).lower() if isinstance(value, bool) else str(value)
            result[variable_name(name)] = self.text(text, path + (name,))
        return result


class _Workflow:
    """The variables that every step of one workflow shares."""

    def __init__(self, data: Mapping[str, object], environ: Mapping[str, str]) -> None:
        self.secrets: list[str] = []
        self._environ = {variable_name(name): value for name, value in environ.items()}
        self.shared = self._expander({}).environment(data.get("env"), ("env",))

    def _expander(self, added: Mapping[str, str]) -> _Expander:
        return _Expander(self._environ, {**self._environ, **added}, self.secrets)

    def fields(self, block: Mapping[str, object], path: YamlPath = ()) -> dict[str, object]:
        """Expand the values of a mapping that is not a step."""
        expander = self._expander(self.shared)
        return {key: expander.value(value, path + (key,)) for key, value in block.items()}

    def step(self, step: object, path: YamlPath) -> object:
        """Expand one step with the workflow's variables and its own."""
        if not isinstance(step, dict):
            return step
        added = self.shared
        for layer in env_layers(step):
            added = {**added, **self._expander(added).environment(layer, path + ("env",))}
        expander = self._expander(added)
        result: dict[str, object] = {}
        for key, value in step.items():
            if key in LITERAL_KEYS and holds_expression(value):
                raise YamlException(f"{format_path(path + (key,))}: an expression cannot be used here")
            if key != "env":
                result[key] = expander.value(value, path + (str(key),))
        if added and any(action in step for action in ENV_ACTIONS):
            result["env"] = added
        if step.get("password"):
            self.secrets.append(str(result["password"]))
        return result


def expand_workflow(data: Mapping[str, object], environ: Mapping[str, str]) -> ExpandedWorkflow:
    """Return a copy of a parsed workflow with its variables filled in.

    A variable is looked up in the step's ``env``, the workflow's ``env`` and ``environ``, in that
    order; a secret in ``environ`` only. Every step that starts a program or a runner gets both
    ``env`` mappings, combined, as its own. Raises ``YamlException`` for a variable that is not
    set. A part that does not have the expected shape is left for the executor to refuse.
    """
    workflow = _Workflow(data, environ)
    result = workflow.fields({key: value for key, value in data.items() if key not in ("env", "jobs")})
    if "jobs" in data:
        result["jobs"] = _jobs(workflow, data["jobs"])
    return ExpandedWorkflow(result, workflow.secrets)


def _jobs(workflow: _Workflow, jobs: object) -> object:
    if not isinstance(jobs, dict):
        return jobs
    result = workflow.fields({key: value for key, value in jobs.items() if key != "steps"}, ("jobs",))
    if "steps" in jobs:
        steps = jobs["steps"]
        result["steps"] = [workflow.step(step, _step_path(step)) for step in steps] \
            if isinstance(steps, list) else steps
    return result


def _step_path(step: object) -> YamlPath:
    """Name a step in an error: its index says little once other files are included."""
    return (f"step {step.get('name')!r}",) if isinstance(step, dict) else ()
