"""The expressions a workflow value may hold.

.. code-block:: text

   ${{ env.NAME }}               a variable
   ${{ env.NAME || 'text' }}     the text when the variable is not set or empty
   ${{ secrets.NAME }}           an environment variable whose value is masked
   ${{ steps.STEP.OUTPUT }}      an output of an earlier step, also with a text after ||

There is nothing else: no operators, no functions and no nesting.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from test_pioneer.utils.exception.exceptions import YamlException

OPENING = "${{"
ENV = "env"
SECRETS = "secrets"
STEPS = "steps"
VARIABLE_NAME = re.compile(r"[A-Za-z_]\w*", re.ASCII)
# How a step must be named so that an expression can name it.
STEP_NAME = re.compile(r"[A-Za-z_][\w-]*", re.ASCII)

_EXPRESSION = re.compile(r"\$\{\{([^{}]*)\}\}")
_REFERENCE = re.compile(
    r"(?:(env|secrets)|steps\.([A-Za-z_][\w-]*))\.([A-Za-z_]\w*)(?: *\|\| *'([^']*)')?", re.ASCII)


class ExpressionError(YamlException):
    """A value holds a ``${{`` that is not one of the supported expressions."""


@dataclass(frozen=True)
class Reference:
    """One expression: ``scope`` is ``env``, ``secrets`` or ``steps``, ``default`` the text after ``||``.

    ``step`` names the step whose output it is, for the scope ``steps``.
    """

    scope: str
    name: str
    default: str | None = None
    step: str | None = None


def has_expression(value: object) -> bool:
    """True when ``value`` is a text that holds an expression, valid or not."""
    return isinstance(value, str) and OPENING in value


def _parse(body: str) -> Reference:
    match = _REFERENCE.fullmatch(body.strip())
    if match is None:
        raise ExpressionError(
            f"unsupported expression '{OPENING}{body}}}}}'; use {OPENING} env.NAME }}}}, "
            f"{OPENING} env.NAME || 'text' }}}}, {OPENING} secrets.NAME }}}} or {OPENING} steps.STEP.OUTPUT }}}}")
    return Reference(match[1] or STEPS, match[3], match[4], match[2])


def split(text: str) -> list[str | Reference]:
    """Return the texts and the expressions that ``text`` consists of, in order.

    Raises ``ExpressionError`` for anything that starts like an expression and is not one.
    """
    if OPENING in _EXPRESSION.sub("", text):
        raise ExpressionError(f"an expression that starts with '{OPENING}' does not end with '}}}}'")
    # The pattern has one group, so every second part is the inside of an expression.
    parts = _EXPRESSION.split(text)
    return [_parse(part) if index % 2 else part for index, part in enumerate(parts) if index % 2 or part]


def references(text: str) -> list[Reference]:
    """Return the expressions of ``text`` in order. Raises ``ExpressionError`` as ``split`` does."""
    return [part for part in split(text) if isinstance(part, Reference)]
