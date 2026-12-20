"""The scene `start_alone` (`--scene <a scene> --scene start_alone`): «Open on» kept as «the session alone», so that
the app starts with no wing shown and nothing selected (the list not drawn, the start card in the pane). Given after
the scene whose rows and settings it keeps: only the start is set, every other setting as that scene left it.
"""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder


def prepare(adapters, root: Path) -> None:
    """The kept settings, with «Open on» the session alone."""
    adapters.store.settings = {**adapters.store.settings, "start": "session_alone"}  # read by the start
