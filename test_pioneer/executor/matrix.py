"""Replace a step with a ``matrix`` by one step for each combination of its variables."""
from __future__ import annotations

import itertools
from collections.abc import Iterator, Mapping, Sequence

from test_pioneer.schema.spec import ACTIONS
from test_pioneer.utils.exception.exceptions import YamlException
from test_pioneer.variables.expansion import EnvLayers, env_layers, env_problem, holds_expression

MATRIX = "matrix"
MAX_COMBINATIONS = 256
_ACTIONS: tuple[str, ...] = tuple(action.key for action in ACTIONS if MATRIX in action.fields)


def _text(value: object) -> str:
    return str(value).lower() if isinstance(value, bool) else str(value)


def _entry_problem(name: object, values: object) -> str | None:
    if not isinstance(values, list) or not values:
        return f"{name} needs a list of values"
    problem = next((found for found in (env_problem(name, value) for value in values) if found), None)
    if problem is not None:
        return problem
    texts = [_text(value) for value in values]
    return f"{name} has the same value twice" if len(set(texts)) < len(texts) else None


def matrix_problem(step: Mapping[object, object]) -> str | None:
    """Say what is wrong with the ``matrix`` of a step."""
    matrix, own = step.get(MATRIX), step.get("env")
    if not isinstance(matrix, dict) or not matrix:
        return "it must be a mapping of variable names to lists of values"
    problem = next((found for found in (_entry_problem(*entry) for entry in matrix.items()) if found), None)
    if problem is not None:
        return problem
    if holds_expression(matrix):
        return "an expression cannot be used here"
    if step.get("outputs") is not None:
        return "such a step cannot have outputs: an expression could not say which combination it means"
    clash = sorted(str(name) for name in set(matrix) & set(own)) if isinstance(own, dict) else []
    if clash:
        return f"{clash[0]} is set in env as well"
    combinations = 1
    for values in matrix.values():
        combinations *= len(values)
    return f"it has {combinations} combinations; at most {MAX_COMBINATIONS} are possible" \
        if combinations > MAX_COMBINATIONS else None


def _combinations(step: Mapping[str, object], matrix: Mapping[str, Sequence[object]]) -> Iterator[dict[str, object]]:
    """Yield the step once per combination, named after its values, the last variable changing fastest."""
    *outer, own = env_layers(step)
    rest = {key: value for key, value in step.items() if key != MATRIX}
    for values in itertools.product(*matrix.values()):
        # Below the step's own env, whose values can use the variables of the matrix.
        layers = EnvLayers((*outer, dict(zip(matrix, values, strict=True)), own))
        yield {**rest, "name": f"{step.get('name')} ({', '.join(map(_text, values))})", "env": layers}


def expand_matrix(steps: Sequence[object]) -> list[object]:
    """Return the steps with each ``matrix`` spelled out. Raises ``YamlException`` for an unusable one."""
    result: list[object] = []
    for step in steps:
        if not isinstance(step, dict) or MATRIX not in step or not any(action in step for action in _ACTIONS):
            result.append(step)
            continue
        problem = matrix_problem(step)
        if problem is not None:
            raise YamlException(f"matrix of step {step.get('name')!r}: {problem}")
        result += _combinations(step, step[MATRIX])
    return result
