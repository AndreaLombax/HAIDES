"""An in-memory settings store: what is saved is what the next load returns; no file is touched. Its refusals are
the real store's own checks (a palette's plain name, an import file's size and text), so the two cannot drift."""
from __future__ import annotations

import copy                                                                  # stored values are not shared
import json                                                                  # a value the real store could not write
from typing import Mapping                                                   # what is stored

from ade.adapters.settings_store import (ASIDE_MAX, SETTINGS_FILE, SettingsStore, StoreError,  # the adapter it
                                         _aside_names, _import_text, _plain_name)  # stands for; its checks, its names


def _stored(data: Mapping[str, object]) -> dict[str, object]:
    """A copy of what the real store would write, refused as it refuses it (not JSON: raised before keeping)."""
    json.dumps(data, allow_nan=False, default=dict)                          # the real store's own serialisation
    return copy.deepcopy(dict(data))                                         # a copy


class FakeSettingsStore:
    """Everything is a dictionary. `imports` maps a path to the text (or bytes) `read_import_file` reads there;
    `asides` maps a copy's name to the settings' text when it was set aside."""
    ADAPTER = SettingsStore                                                  # checked against it

    def __init__(self):
        """A first start: nothing stored."""
        self.settings: dict[str, object] = {}                                # settings.json
        self.layout: dict[str, object] = {}                                  # layout.json
        self.keys: dict[str, object] | None = None                           # keys.json; None: no file
        self.themes: dict[str, dict[str, object]] = {}                       # themes/<name>.json
        self.imports: dict[str, str | bytes] = {}                            # files a test offers for import
        self.asides: dict[str, str] = {}                                     # settings.json.refused-<stamp>: its text

    def load_settings(self) -> dict[str, object]:
        """What was saved, or `{}`."""
        return copy.deepcopy(self.settings)                                  # a copy

    def save_settings(self, data: Mapping[str, object]) -> None:
        """Keep it."""
        self.settings = _stored(data)                                        # a copy

    def set_aside_settings(self) -> str | None:
        """The settings as stored, as JSON text, kept under the real store's next free name (its clock, its
        numbers); the settings stay. None when nothing is stored (an empty mapping is no file here)."""
        if not self.settings:                                                # a first start
            return None                                                      # nothing to keep
        return self._aside(json.dumps(self.settings, ensure_ascii=False))    # as the file would hold it

    def _aside(self, text: str) -> str:
        """`text` kept under the first name of the real store's names not taken; refused as the real one refuses."""
        name = next((n for n in _aside_names() if n not in self.asides), None)  # the stamp, then numbered
        if name is None:                                                     # every name of the second taken
            raise StoreError(f"{SETTINGS_FILE}: cannot be kept aside: {ASIDE_MAX} copies of this second are there "
                             "already")                                      # the real store's words
        self.asides[name] = text                                             # kept
        return name                                                          # as the real store answers

    def load_layout(self) -> dict[str, object]:
        """What was saved, or `{}`."""
        return copy.deepcopy(self.layout)                                    # a copy

    def save_layout(self, data: Mapping[str, object]) -> None:
        """Keep it."""
        self.layout = _stored(data)                                          # a copy

    def load_keys(self) -> dict[str, object] | None:
        """The key map, or None when none was set."""
        return copy.deepcopy(self.keys)                                      # a copy, or None

    def list_themes(self) -> list[str]:
        """The stored palettes' names, sorted."""
        return sorted(self.themes)                                           # as the real one lists files

    def read_theme(self, name: str) -> dict[str, object]:
        """One stored palette; a missing one is refused as the real store refuses it."""
        if _plain_name(name) not in self.themes:                             # a path, or no such file
            raise StoreError(f"themes/{name}.json: no such palette")         # named
        return copy.deepcopy(self.themes[name])                              # a copy

    def write_theme(self, name: str, data: Mapping[str, object]) -> None:
        """Keep it under its name; a name that is not a plain file name is refused."""
        self.themes[_plain_name(name)] = _stored(data)                       # a copy

    def read_import_file(self, path: str, max_bytes: int) -> str:
        """The text a test offered for `path`, bounded and checked as the real read is."""
        if path not in self.imports:                                         # no such file
            raise StoreError(f"{path}: no such file")                        # named
        offered = self.imports[path]                                         # text or bytes
        data = offered.encode("utf-8") if isinstance(offered, str) else offered  # as on disk
        return _import_text(path, data[:max_bytes + 1], max_bytes)           # the real check
