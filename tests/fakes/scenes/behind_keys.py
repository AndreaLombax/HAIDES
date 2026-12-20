"""The scene `behind_keys` (`--scene waits --scene behind --scene behind_keys`): a stored `keys.json` that is the
default key map without a chord for `restart`. A stored map replaces the default one whole (`usecases/settings`), so
`r` restarts nothing; the key menu still draws `restart to update`, with no key, and a press on it still works.
"""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder

from ade.model.keymap import DEFAULT_KEYS                                    # the default map, as a first start has it


def prepare(adapters, root: Path) -> None:
    """`keys.json` holds every default chord but the one of `restart`."""
    adapters.store.keys = {chord: value for chord, value in DEFAULT_KEYS.items() if value != "restart"}  # no `r`
