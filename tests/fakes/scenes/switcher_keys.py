"""The scene `switcher_keys` (`--scene switcher --scene switcher_keys`): a key map the person kept from before the
switch's chord existed: the default map without the chord bound to `page:switch`. The kept map is used as it is
stored, so no chord opens the box; the arrows and the start card's line still do.
"""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder

from ade.model.keymap import DEFAULT_KEYS                                    # the map of today


def prepare(adapters, root: Path) -> None:
    """`keys.json` with every default chord but the switch's."""
    adapters.store.keys = {chord: value for chord, value in DEFAULT_KEYS.items() if value != "page:switch"}  # as kept
