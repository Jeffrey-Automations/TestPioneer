"""The expressions a workflow value may hold.

.. code-block:: text

   ${{ env.NAME }}               a variable
   ${{ env.NAME || 'text' }}     the text when the variable is not set or empty
   ${{ secrets.NAME }}           an environment variable whose value is masked

There is nothing else: no operators, no functions and no nesting.
"""
from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass

from test_pioneer.utils.exception.exceptions import YamlException

OPENING = "${{"
ENV = "env"
SECRETS = "secrets"
VARIABLE_NAME = re.compile(r"[A-Za-z_]\w*", re.ASCII)

_EXPRESSION = re.compile(r"\$\{\{([^{}]*)\}\}")
_REFERENCE = re.compile(r"(env|secrets)\.([A-Za-z_]\w*)(?: *\|\| *'([^']*)')?", re.ASCII)


class ExpressionError(YamlException):
    """A value holds a ``${{`` that is not one of the supported expressions."""


@dataclass(frozen=True)
class Reference:
    """One expression: ``scope`` is ``env`` or ``secrets``, ``default`` the text after ``||``."""

    scope: str
    name: str
    default: str | None = None


def has_expression(value: object) -> bool:
    """True when ``value`` is a text that holds an expression, valid or not."""
    return isinstance(value, str) and OPENING in value


def _parse(body: str) -> Reference:
    match = _REFERENCE.fullmatch(body.strip())
    if match is None:
        raise ExpressionError(
            f"unsupported expression '{OPENING}{body}}}}}'; use {OPENING} env.NAME }}}}, "
            f"{OPENING} env.NAME || 'text' }}}} or {OPENING} secrets.NAME }}}}")
    return Reference(match[1], match[2], match[3])


def expand(text: str, resolve: Callable[[Reference], str]) -> str:
    """Replace every expression in ``text`` by what ``resolve`` returns for it.

    The inserted text is not looked at again. Raises ``ExpressionError`` for anything that starts
    like an expression and is not one.
    """
    # Checked before anything is inserted, so a value that holds "${{" itself is left alone.
    if OPENING in _EXPRESSION.sub("", text):
        raise ExpressionError(f"an expression that starts with '{OPENING}' does not end with '}}}}'")
    return _EXPRESSION.sub(lambda match: resolve(_parse(match[1])), text)


def references(text: str) -> list[Reference]:
    """Return the expressions of ``text`` in order. Raises ``ExpressionError`` as ``expand`` does."""
    found: list[Reference] = []

    def note(reference: Reference) -> str:
        found.append(reference)
        return ""

    expand(text, note)
    return found
