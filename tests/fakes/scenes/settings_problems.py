"""The scene `settings_problems` (`--scene settings_problems`): a start whose settings
file holds a refused value and whose key map names no command, so that the page says both (the key menu's line once,
the settings panel's top while they last). Every value here is made up."""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder


def prepare(adapters, root: Path) -> None:
    """A refused size in the settings, an unknown command in the key map."""
    adapters.store.settings = {"size": 99}                                   # beyond the size's limits
    adapters.store.keys = {"ctrl+z": "made-up-command"}                      # no such command in the table
