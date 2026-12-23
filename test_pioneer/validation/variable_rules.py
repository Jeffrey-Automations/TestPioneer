"""Lint rules for variables: expressions, ``env`` mappings and secrets written into the workflow."""
from __future__ import annotations

import os
from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass

from test_pioneer.models.diagnostic import Diagnostic, Severity, YamlPath
from test_pioneer.validation.yaml_loader import YamlDocument
from test_pioneer.variables.expansion import LITERAL_KEYS, env_problem, holds_expression, variable_name
from test_pioneer.variables.expressions import SECRETS, STEPS, ExpressionError, Reference, has_expression, references

_STEPS: YamlPath = ("jobs", "steps")


@dataclass(frozen=True)
class _Names:
    """The variables that exist: ``secrets`` in the environment, ``env`` in the workflow as well."""

    secrets: frozenset[str]
    env: frozenset[str]

    def with_block(self, block: object) -> _Names:
        """Return the names once an ``env`` mapping is added."""
        return _Names(self.secrets, self.env | env_names(block))


def env_names(block: object) -> frozenset[str]:
    """Return the variables that an ``env`` mapping sets."""
    names = block if isinstance(block, dict) else ()
    return frozenset(variable_name(name) for name in names if isinstance(name, str))


class _VariableRules:
    """Checks one document; a node that aliases share is checked where it is met first."""

    def __init__(self, document: YamlDocument) -> None:
        self._document = document
        self._visited: set[int] = set()

    def _problem(self, severity: Severity, code: str, message: str, path: YamlPath,
                 on_key: bool = False) -> Diagnostic:
        line, column = self._document.position(path, on_key)
        return Diagnostic(severity, code, message, path, line, column)

    def check(self, data: Mapping[object, object], inherited: frozenset[str]) -> Iterator[Diagnostic]:
        """Yield the problems of the whole workflow; ``inherited`` are variables from outside it."""
        environ = frozenset(variable_name(name) for name in os.environ)
        machine = _Names(environ, environ | inherited)
        yield from self._check_env(data.get("env"), ("env",), machine)
        names = machine.with_block(data.get("env"))
        for key, value in data.items():
            if key not in ("env", "jobs"):
                yield from self._check_value(value, (str(key),), names)
        jobs = data.get("jobs")
        steps = jobs.get("steps") if isinstance(jobs, dict) else None
        for index, step in enumerate(steps if isinstance(steps, list) else ()):
            if isinstance(step, dict):
                yield from self._check_step(step, _STEPS + (index,), names)

    def _check_step(self, step: Mapping[object, object], path: YamlPath, names: _Names) -> Iterator[Diagnostic]:
        yield from self._check_env(step.get("env"), path + ("env",), names.with_block(step.get("matrix")))
        own = names.with_block(step.get("matrix")).with_block(step.get("env"))
        for key, value in step.items():
            where = path + (str(key),)
            if key in LITERAL_KEYS and holds_expression(value):
                yield self._problem(Severity.ERROR, "invalid-expression",
                                    f"an expression cannot be used in '{key}'", where)
            elif key != "env":
                yield from self._check_value(value, where, own)
        password = step.get("password")
        if password and not has_expression(password):
            yield self._problem(Severity.WARNING, "plain-text-secret",
                                "the password is written in the workflow; use ${{ secrets.NAME }} and set the "
                                "environment variable NAME", path + ("password",))

    def _check_env(self, block: object, path: YamlPath, names: _Names) -> Iterator[Diagnostic]:
        for name, value in block.items() if isinstance(block, dict) else ():
            where = path + (str(name),)
            problem = env_problem(name, value)
            if problem is not None:
                yield self._problem(Severity.ERROR, "invalid-env", problem, where, on_key=True)
            else:
                yield from self._check_value(value, where, names)

    def _check_value(self, value: object, path: YamlPath, names: _Names) -> Iterator[Diagnostic]:
        if isinstance(value, str):
            yield from self._check_text(value, path, names)
        elif isinstance(value, (dict, list)) and id(value) not in self._visited:
            self._visited.add(id(value))
            entries = value.items() if isinstance(value, dict) else enumerate(value)
            for key, item in entries:
                yield from self._check_value(item, path + (key if isinstance(key, int) else str(key),), names)

    def _check_text(self, text: str, path: YamlPath, names: _Names) -> Iterator[Diagnostic]:
        try:
            found = references(text)
        except ExpressionError as error:
            yield self._problem(Severity.ERROR, "invalid-expression", str(error), path)
            return
        for reference in found:
            if reference.scope == STEPS:
                if path[:2] != _STEPS:
                    yield self._problem(Severity.ERROR, "invalid-expression",
                                        "the output of a step can only be used in a step", path)
                continue
            known = names.secrets if reference.scope == SECRETS else names.env
            if reference.default is None and variable_name(reference.name) not in known:
                yield self._problem(Severity.WARNING, "undefined-variable",
                                    f"the environment variable {reference.name} is not set here; the workflow does "
                                    "not start without it", path)


def used_outputs(value: object, path: YamlPath,
                 visited: set[int] | None = None) -> Iterator[tuple[YamlPath, Reference]]:
    """Yield the outputs of other steps that the texts in ``value`` use, with where each is used."""
    visited = visited if visited is not None else set()
    if has_expression(value):
        try:
            found = references(str(value))
        except ExpressionError:
            return
        yield from ((path, reference) for reference in found if reference.scope == STEPS)
    elif isinstance(value, (dict, list)) and id(value) not in visited:
        visited.add(id(value))
        entries = value.items() if isinstance(value, dict) else enumerate(value)
        for key, item in entries:
            yield from used_outputs(item, path + (key if isinstance(key, int) else str(key),), visited)


def check_variables(document: YamlDocument, inherited: Iterable[str] = ()) -> list[Diagnostic]:
    """Return the problems with the variables of a parsed workflow.

    ``inherited`` are the variables that the workflows including this one set.
    """
    if not isinstance(document.data, dict):
        return []
    return list(_VariableRules(document).check(document.data, frozenset(inherited)))
