"""Values that a step hands to the steps after it.

A step names them in ``outputs`` with the file that holds each. They are read when the step has
passed, and a later step uses them as ``${{ steps.STEP.OUTPUT }}``. Until that step starts, a text
with such an expression is a ``LateText``.
"""
from __future__ import annotations

import json
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from test_pioneer.artifacts.collect import changed_since, inside, pattern_refusal
from test_pioneer.schema.spec import OUTPUT_FIELDS
from test_pioneer.utils.exception.exceptions import YamlException
from test_pioneer.variables.expressions import OPENING, STEP_NAME, VARIABLE_NAME, Reference

Step = Mapping[str, object]
# An output is a token, an ID or a port, not a document.
MAX_FILE_SIZE = 1024 * 1024


class OutputError(YamlException):
    """An output could not be read, or a step needs one that is not there."""


@dataclass(frozen=True)
class LateText:
    """A text that holds outputs of earlier steps: what is known, and the expressions that are not."""

    parts: tuple[str | Reference, ...]

    def __str__(self) -> str:
        """Return the text for a message, with the expressions as they are written."""
        return "".join(part if isinstance(part, str) else f"{OPENING} steps.{part.step}.{part.name} }}}}"
                       for part in self.parts)


def join(parts: Sequence[str | LateText]) -> str | LateText:
    """Put a text together; it is a ``LateText`` when one of its parts is."""
    if not any(isinstance(part, LateText) for part in parts):
        return "".join(str(part) for part in parts)
    return LateText(tuple(piece for part in parts for piece in (part.parts if isinstance(part, LateText) else (part,))))


def output_names(step: Mapping[object, object]) -> frozenset[str]:
    """Return the names of the outputs that a step declares."""
    block = step.get("outputs")
    return frozenset(str(name) for name in block) if isinstance(block, dict) else frozenset()


def outputs_problem(step_name: object, name: object, spec: object) -> str | None:
    """Say what is wrong with one entry of ``outputs``."""
    if not isinstance(step_name, str) or STEP_NAME.fullmatch(step_name) is None:
        return "a step with outputs needs a name of letters, digits, _ and -, so that an expression can name it"
    if not isinstance(name, str) or VARIABLE_NAME.fullmatch(name) is None:
        return f"{name!r} is not an output name; use letters, digits and _"
    if not isinstance(spec, dict) or not isinstance(spec.get("file"), (str, LateText)) or not spec["file"]:
        return f"output {name} needs 'file', the file that holds its value"
    unknown = sorted(str(key) for key in spec if key not in OUTPUT_FIELDS)
    if unknown:
        return f"output {name} has the unknown key {unknown[0]!r}; use {', '.join(OUTPUT_FIELDS)}"
    if not isinstance(spec.get("key", ""), (str, LateText)) or not isinstance(spec.get("secret", False), bool):
        return f"output {name}: 'key' must be a text and 'secret' true or false"
    refusal = pattern_refusal(spec["file"]) if isinstance(spec["file"], str) else None
    return f"output {name} cannot be read from {spec['file']!r}: {refusal}" if refusal else None


def check_outputs(steps: Sequence[Step]) -> None:
    """Raise ``YamlException`` for ``outputs`` that cannot be used."""
    for step in steps:
        block = step.get("outputs")
        if block is None:
            continue
        if not isinstance(block, dict):
            raise YamlException(f"outputs of step {step.get('name')!r} must be a mapping of names to files")
        for name, spec in block.items():
            problem = outputs_problem(step.get("name"), name, spec)
            if problem is not None:
                raise YamlException(f"outputs of step {step.get('name')!r}: {problem}")


def _pick(document: object, key: str) -> object:
    """Return what a dotted ``key`` such as ``data.users.0.id`` leads to."""
    for part in key.split("."):
        if isinstance(document, dict) and part in document:
            document = document[part]
        elif isinstance(document, list) and part.isdecimal() and int(part) < len(document):
            document = document[int(part)]
        else:
            raise OutputError(f"it has no {key!r}")
    return document


def _value(path: Path, key: str | None, since: float) -> str:
    if not path.is_file():
        raise OutputError("the file does not exist")
    if not inside(path.resolve(), Path.cwd().resolve()):
        raise OutputError("it leads out of the working directory")
    if not changed_since(path, since):
        raise OutputError("the file is older than this run")
    if path.stat().st_size > MAX_FILE_SIZE:
        raise OutputError(f"the file is larger than {MAX_FILE_SIZE} bytes")
    text = path.read_text(encoding="utf-8-sig")
    if key is None:
        return text.strip()
    # Numbers stay as they are written: 1.10 must not become 1.1.
    value = _pick(json.loads(text, parse_int=str, parse_float=str), key)
    if isinstance(value, bool):
        return str(value).lower()
    if not isinstance(value, str):
        raise OutputError(f"{key!r} is not a text, a number, or true or false")
    return value


def _read(spec: Mapping[str, object], since: float) -> str:
    file, key = str(spec["file"]), spec.get("key")
    refusal = pattern_refusal(file)
    if refusal is not None:
        raise OutputError(f"{file}: {refusal}")
    try:
        return _value(Path(file), None if key is None else str(key), since)
    except (OSError, ValueError, RecursionError) as error:
        # The JSON error quotes no content; the file may hold a secret.
        raise OutputError(f"{file}: {error}") from error
    except OutputError as error:
        raise OutputError(f"{file}: {error}") from error


@dataclass
class StepOutputs:
    """The outputs of the steps that have run. Only files changed after ``since`` are read."""

    since: float
    add_secret: Callable[[str], None]
    _values: dict[tuple[str, str], str] = field(default_factory=dict)

    def read(self, step: Step) -> None:
        """Read the outputs that a step declares. Raises ``OutputError`` for one that is not there."""
        block = step.get("outputs")
        for name, spec in block.items() if isinstance(block, dict) else ():
            try:
                value = _read(spec, self.since)
            except OutputError as error:
                raise OutputError(f"output {name} could not be read from {error}") from error
            if spec.get("secret") and value:
                self.add_secret(value)
            self._values[str(step.get("name")), str(name)] = value

    def _resolve(self, part: str | Reference) -> str:
        if isinstance(part, str):
            return part
        value = self._values.get((str(part.step), part.name))
        if not value and part.default is not None:
            return part.default
        if value is None:
            raise OutputError(f"step {part.step!r} has given no output {part.name!r}")
        return value

    def _fill(self, node: object, done: dict[int, object]) -> object:
        """Return a copy of ``node`` without late texts; ``done`` ends one that contains itself."""
        if isinstance(node, LateText):
            return "".join(map(self._resolve, node.parts))
        if id(node) in done:
            return done[id(node)]
        if isinstance(node, dict):
            mapping: dict[object, object] = {}
            done[id(node)] = mapping
            mapping.update((key, self._fill(item, done)) for key, item in node.items())
            return mapping
        if isinstance(node, list):
            items: list[object] = []
            done[id(node)] = items
            items.extend(self._fill(item, done) for item in node)
            return items
        return node

    def fill(self, step: Step) -> Step:
        """Return a step with the outputs it uses. Raises ``OutputError`` for one that is not there."""
        done: dict[int, object] = {}
        filled = {key: self._fill(value, done) for key, value in step.items()}
        if isinstance(step.get("password"), LateText):
            self.add_secret(str(filled["password"]))
        return filled
