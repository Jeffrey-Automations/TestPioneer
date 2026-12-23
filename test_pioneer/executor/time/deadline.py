"""A point in time after which a step, or the whole workflow, has run too long."""
from __future__ import annotations

import time
from dataclasses import dataclass


@dataclass(frozen=True)
class Deadline:
    """When something must be done, and what to say when it is not."""

    expires: float
    message: str

    @classmethod
    def after(cls, seconds: float, subject: str) -> Deadline:
        """Return the deadline ``seconds`` from now; ``subject`` names what it limits."""
        return cls(time.monotonic() + seconds, f"{subject} timed out after {seconds} s")

    def remaining(self) -> float:
        """Seconds left, 0 once the deadline has passed."""
        return max(0.0, self.expires - time.monotonic())

    def expired(self) -> bool:
        """True once the deadline has passed."""
        return time.monotonic() >= self.expires


def earliest(*deadlines: Deadline | None) -> Deadline | None:
    """Return the deadline that comes first, ignoring those that are not set."""
    return min((deadline for deadline in deadlines if deadline is not None),
               key=lambda deadline: deadline.expires, default=None)
