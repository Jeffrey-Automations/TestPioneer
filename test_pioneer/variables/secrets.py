"""Keep secret values out of what a run leaves behind.

``masked`` names the secrets for the length of a run. While it is active the TestPioneer log, the
execution log, the result, the console output of the runners and the text files in their artifact
directories show ``***`` in place of each.
"""
from __future__ import annotations

import html
import json
import re
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import replace
from pathlib import Path
from urllib.parse import quote

from test_pioneer.models.result import RunResult

MASK = "***"
# Replacing a shorter value would garble the log more than it would hide.
MIN_LENGTH = 4
_TEXT_SUFFIXES: frozenset[str] = frozenset({
    ".log", ".txt", ".out", ".err", ".json", ".xml", ".html", ".htm", ".csv", ".md", ".har",
})


def _forms(secret: str) -> set[str]:
    """Return a secret as it looks in plain text, JSON, a Python literal, HTML and a URL.

    Logs are read line by line, so a secret of several lines is hidden line by line.
    """
    forms: set[str] = set()
    for line in secret.splitlines():
        if len(line.strip()) < MIN_LENGTH:
            continue
        forms |= {line, json.dumps(line)[1:-1], json.dumps(line, ensure_ascii=False)[1:-1],
                  repr(line)[1:-1], html.escape(line), quote(line, safe="")}
    return forms


class SecretMask:
    """Replaces a set of secrets in texts and in the bytes of a file.

    ``incomplete`` is true when one of them, or a line of it, is too short to be replaced.
    """

    def __init__(self, secrets: Iterable[str]) -> None:
        self.secrets = frozenset(secrets)
        self.incomplete = any(0 < len(line.strip()) < MIN_LENGTH for secret in self.secrets
                              for line in secret.splitlines())
        forms = {form for secret in self.secrets for form in _forms(secret)}
        # The longest first: one secret can be the beginning of another.
        ordered = sorted(forms, key=len, reverse=True)
        self._text = re.compile("|".join(re.escape(form) for form in ordered)) if ordered else None
        self._data = re.compile(b"|".join(re.escape(form.encode("utf-8", "replace")) for form in ordered)) \
            if ordered else None

    def text(self, value: str) -> str:
        """Return ``value`` without the secrets."""
        return value if self._text is None else self._text.sub(MASK, value)

    def data(self, value: bytes) -> bytes:
        """Return ``value`` without the secrets, which it holds as UTF-8 or ASCII."""
        return value if self._data is None else self._data.sub(MASK.encode("ascii"), value)

    def file(self, path: Path) -> None:
        """Remove the secrets from a text file. Raises ``OSError`` when it cannot be rewritten."""
        if path.is_symlink() or path.suffix.lower() not in _TEXT_SUFFIXES:
            return
        content = path.read_bytes()
        cleaned = self.data(content)
        if cleaned != content:
            path.write_bytes(cleaned)


_ACTIVE: ContextVar[SecretMask | None] = ContextVar("test_pioneer_secret_mask", default=None)


def active_mask() -> SecretMask | None:
    """Return the mask of the run in progress, or ``None`` when it has no secrets."""
    return _ACTIVE.get()


def mask(text: str) -> str:
    """Return ``text`` without the secrets of the run in progress."""
    current = _ACTIVE.get()
    return text if current is None else current.text(text)


@contextmanager
def masked(secrets: Iterable[str]) -> Iterator[None]:
    """Hide ``secrets``, and those of a run this one is part of, for the length of the block."""
    outer = _ACTIVE.get()
    values = {secret for secret in secrets if secret} | (outer.secrets if outer is not None else frozenset())
    token = _ACTIVE.set(SecretMask(values) if values else None)
    try:
        yield
    finally:
        _ACTIVE.reset(token)


def add_secret(secret: str) -> None:
    """Hide a value that became known only now, for the rest of the ``masked`` block in progress."""
    outer = _ACTIVE.get()
    _ACTIVE.set(SecretMask({secret} | (outer.secrets if outer is not None else frozenset())))


def _optional(text: str | None) -> str | None:
    return None if text is None else mask(text)


def mask_result(result: RunResult) -> None:
    """Remove the secrets from every free text of a result."""
    result.message = _optional(result.message)
    result.warnings = [mask(warning) for warning in result.warnings]
    for step in result.steps:
        step.message = _optional(step.message)
    for runner in result.runners:
        runner.script = mask(runner.script)
        runner.message = _optional(runner.message)
        runner.cases = [replace(case, name=mask(case.name), message=_optional(case.message)) for case in runner.cases]
