"""The scene `empty`: a first start with no session at all (the fake CLI lists nothing)."""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder


def prepare(adapters, root: Path) -> None:
    """The list is empty, as on a machine where Claude Code has never run in the background."""
    adapters.cli.entries = []                                                # what the next read returns
