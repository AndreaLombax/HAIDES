"""The scene `elsewhere_only` (`--scene elsewhere_only`): every listed session runs outside
the app (the default fixture's three rows named strangers): the list holds no own session. Nothing else changes.
"""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder

from tests.fakes.own import all_but                                          # the fakes' claim policy


def prepare(adapters, root: Path) -> None:
    """Every row of the list as it is now named a stranger."""
    adapters.claim = all_but(entry.get("id") or entry.get("sessionId") for entry in adapters.cli.entries)  # none own
