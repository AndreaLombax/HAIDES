"""The scene `waits_keys` (`--scene waits --scene waits_keys`): a stored `keys.json` that is the
default key map without `w`. A stored map replaces the default one whole (`usecases/settings`), so with it no key goes
to the next session that waits: the key menu shows no `w`, and the head still says who waits and for how long.
"""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder

from ade.model.keymap import DEFAULT_KEYS                                    # the default map, as a first start has it


def prepare(adapters, root: Path) -> None:
    """`keys.json` holds every default chord but `w`."""
    adapters.store.keys = {chord: value for chord, value in DEFAULT_KEYS.items() if value != "page:waiting"}  # no `w`
