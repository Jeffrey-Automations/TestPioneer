"""Release helper for the stable channel, ``test_pioneer`` on PyPI.

``.github/workflows/publish.yml`` runs it for each push to ``main`` with the existing tags on standard input:
``git tag --list 'v*' | python scripts/stable_release.py``. It writes the version to release to
``pyproject.toml`` and as ``new_version`` to ``$GITHUB_OUTPUT``.

A version that has no tag yet is released as it stands: writing ``1.0.0`` to ``pyproject.toml`` is how a new
major or minor version starts. Otherwise the next patch that has no tag is released.
"""
from __future__ import annotations

import os
import re
import sys
from collections.abc import Collection
from pathlib import Path

VERSION_LINE = re.compile(r'^version\s*=\s*"(\d+)\.(\d+)\.(\d+)"', re.MULTILINE)


def version_to_release(project: str, tags: Collection[str]) -> str:
    """Return the first version without a tag, from the one in the text of ``pyproject.toml`` upwards."""
    if not tags:
        raise SystemExit("no tags on standard input: every version would look unreleased")
    match = VERSION_LINE.search(project)
    if match is None:
        raise SystemExit("pyproject.toml needs an X.Y.Z version")
    major, minor, patch = (int(part) for part in match.groups())
    while f"v{major}.{minor}.{patch}" in tags:
        patch += 1
    return f"{major}.{minor}.{patch}"


def main(tags: Collection[str]) -> int:
    """Write the version to release where the package and the workflow read it."""
    path = Path("pyproject.toml")
    project = path.read_text(encoding="utf-8")
    version = version_to_release(project, tags)
    path.write_text(VERSION_LINE.sub(f'version = "{version}"', project, count=1), encoding="utf-8", newline="\n")
    output = os.environ.get("GITHUB_OUTPUT")
    if output:
        with open(output, "a", encoding="utf-8") as handle:
            handle.write(f"new_version={version}\n")
    print(f"Releasing {version}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.stdin.read().split()))
