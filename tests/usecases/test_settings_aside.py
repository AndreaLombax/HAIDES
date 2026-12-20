"""A refused settings file is set aside before it is written over: while `load`'s problem `settings` stands, the first
change copies the file as found beside it (`settings.json.refused-<stamp>`) and only then writes the settings whole;
a copy that fails refuses the change in words and writes nothing. No copy without that problem (none, the palette's
alone, a first start). The service over the REAL store inside `tmp_path` (made-up folders), so that bytes are read
back; the adapters' clock stood still at a made-up instant.
"""
import json                                                                  # the new file, read back
import os                                                                    # a folder made read-only
from pathlib import Path                                                     # folders

import pytest                                                                # a refusal

from ade.adapters import settings_store                                      # its clock, stood still
from ade.adapters.env import Env                                             # a made-up environment
from ade.adapters.settings_store import SettingsStore, StoreError            # the real store; its refusal
from tests.fakes.clock import FakeClock                                      # a made-up instant
from tests.usecases.settings_rig import Settled                              # the service over the fakes

ASIDE = "settings.json.refused-20270115T080000Z"                             # the copy's name at the fake instant
WORDS = ". A change keeps the file as found beside it, as settings.json.refused-<time>"  # what a change will do


@pytest.fixture(autouse=True)
def still(monkeypatch):
    """The adapters' clock stood still at the fake clock's instant."""
    monkeypatch.setattr(settings_store, "_CLOCK", FakeClock(), raising=False)  # the fake clock's made-up instant


def started(root: Path, raw: bytes | None) -> "tuple[Settled, Path]":
    """The service over the real store whose `settings.json` holds `raw` (None: no file), loaded as at start."""
    folder = root / "config" / "haides"                                      # the config folder
    if raw is not None:                                                      # a file of the person's
        folder.mkdir(parents=True)                                           # as a start made it
        (folder / "settings.json").write_bytes(raw)                          # as found
    env = {"HOME": str(root / "home"), "XDG_CONFIG_HOME": str(root / "config"), "XDG_DATA_HOME": str(root / "data")}
    s = Settled(SettingsStore(Env(env)))                                     # the real store, made-up folders
    s.service.load()                                                         # at start
    return s, folder                                                         # the rig, where the files are


def names(folder: Path) -> list[str]:
    """The files of the config folder, sorted."""
    return sorted(p.name for p in folder.iterdir()) if folder.exists() else []  # none before a first write


@pytest.mark.parametrize("raw", [b'{"size": 15, "made_up_key": true}\n', b'{"size": 15,\n  damaged'],
                         ids=["unknown-key", "not-json"])
def test_the_file_is_kept_aside_then_the_change_is_written(raw, tmp_path):
    """A file with an unknown key, or not JSON: the problem says what a change will do; the change copies the bytes
    as found, then writes a valid file holding it; the problem leaves and the copy's name is logged.
    Would catch: the person's file replaced by the defaults plus one change with no copy kept."""
    s, folder = started(tmp_path, raw)                                       # the start's problem
    assert [p["message"].endswith(WORDS) for p in s.settings["problems"]] == [True]  # said, the form only
    s.service.set_size(14)                                                   # the first change
    assert names(folder) == ["settings.json", ASIDE] and (folder / ASIDE).read_bytes() == raw  # kept as found
    written = json.loads((folder / "settings.json").read_text(encoding="utf-8"))  # the new file
    assert written["size"] == 14 and "made_up_key" not in written            # valid, the change in it
    assert s.settings["problems"] == [] and ("settings.aside", {"name": ASIDE}) in s.log.events  # gone; logged


def test_a_copy_that_fails_refuses_the_change_and_writes_nothing(tmp_path):
    """The folder refuses the copy: the change raises in words naming the file; the file byte for byte as it was,
    the problem still said, nothing pushed as changed. Would catch: the defaults written over a file never kept."""
    raw = b'{"size": 99}\n'                                                  # a refused value
    s, folder = started(tmp_path, raw)                                       # the start's problem
    os.chmod(folder, 0o500)                                                  # no new file in the folder
    try:
        with pytest.raises(StoreError, match=r"the change is not saved.*settings\.json"):  # refused, named
            s.service.set_size(14)
    finally:
        os.chmod(folder, 0o700)                                              # as the store made it
    assert names(folder) == ["settings.json"] and (folder / "settings.json").read_bytes() == raw  # untouched
    assert len(s.settings["problems"]) == 1 and s.settings["values"]["size"] == 13  # still said; the defaults


@pytest.mark.parametrize("stored", [None, {"size": 15}, {"palette": "made-up gone"}],
                         ids=["first-start", "no-problem", "palette-alone"])
def test_no_copy_without_the_settings_problem(stored, tmp_path):
    """No file, a file with no problem, a palette that cannot be used (the settings file itself is fine): the change
    is written, nothing is kept beside it. Would catch: a copy at every change, or one for another file's problem."""
    raw = None if stored is None else json.dumps(stored).encode()            # the person's file, if any
    s, folder = started(tmp_path, raw)                                       # loaded
    s.service.set_size(14)                                                   # a change
    assert names(folder) == ["settings.json"] and not [e for e in s.log.events if e[0] == "settings.aside"]
