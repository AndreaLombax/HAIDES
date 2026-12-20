"""Contract of `SettingsStore.set_aside_settings`: the settings file as found, copied beside it under
`settings.json.refused-<stamp>` before a whole write replaces it; the file itself stays. The same cases on the real
store (inside `tmp_path`, the app's folders pointed there) and on the fake; the bytes, the mode and the system's
refusals on the real store alone. The stamp is the adapters' clock, stood still here at a made-up instant.
"""
import json                                                                  # what a copy holds
import os                                                                    # a file's bytes, written by hand
import stat                                                                  # a copy's mode
from pathlib import Path                                                     # folders

import pytest                                                                # parametrised sides

from ade.adapters import settings_store                                      # its clock, stood still
from ade.adapters.env import Env                                             # a made-up environment
from ade.adapters.settings_store import SettingsStore, StoreError            # under test
from tests.fakes.clock import FakeClock                                      # a made-up instant
from tests.fakes.settings_store import FakeSettingsStore                     # the same contract, in memory

FIRST = "settings.json.refused-20270115T080000Z"                             # the fake clock's second, as a name
KEPT = {"size": 99, "made_up_key": "made-up value"}                          # a refused value, an unknown key


@pytest.fixture(autouse=True)
def still(monkeypatch):
    """The adapters' clock stood still at the fake clock's instant, for both sides."""
    monkeypatch.setattr(settings_store, "_CLOCK", FakeClock(), raising=False)  # the fake clock's made-up instant


def environ(root: Path) -> dict[str, str]:
    """The app's folders under the test's own folder; nothing of the person's."""
    return {"HOME": str(root / "home"), "XDG_CONFIG_HOME": str(root / "config"), "XDG_DATA_HOME": str(root / "data")}


def store_of(which: str, root: Path):
    """The real store over `root`, or the fake."""
    return SettingsStore(Env(environ(root))) if which == "real" else FakeSettingsStore()  # either side


def asides(which: str, store, root: Path) -> dict[str, str]:
    """Every copy kept so far, name → text: the files beside the settings, or the fake's record."""
    if which == "fake":                                                      # in memory
        return dict(store.asides)                                            # as recorded
    folder = root / "config" / "haides"                                      # the config folder
    return {p.name: p.read_text(encoding="utf-8") for p in sorted(folder.glob("settings.json.refused-*"))}


def occupy(which: str, store, root: Path, name: str) -> None:
    """A file already there under `name`, with made-up text of its own."""
    if which == "fake":                                                      # in memory
        store.asides[name] = "made-up earlier copy"                          # taken
        return                                                               # done
    (root / "config" / "haides" / name).write_text("made-up earlier copy", encoding="utf-8")  # on disk


@pytest.mark.parametrize("which", ["real", "fake"])
def test_the_file_as_found_is_copied_beside_it_and_stays_in_place(which, tmp_path):
    """The copy's name is the stamp's; it holds the file as found; the settings file is still there, as it was.
    Would catch: a rename (a failed save after it would lose the file), or a copy of something else."""
    store = store_of(which, tmp_path)                                        # either side
    store.save_settings(KEPT)                                                # the person's file
    assert store.set_aside_settings() == FIRST                               # named by the second
    assert {name: json.loads(text) for name, text in asides(which, store, tmp_path).items()} == {FIRST: KEPT}
    assert store.load_settings() == KEPT                                     # still in place


@pytest.mark.parametrize("which", ["real", "fake"])
def test_a_name_already_taken_is_never_written_over(which, tmp_path):
    """A copy of the same second takes `-2`, `-3`, … up to `-9`; then the set-aside is refused in words naming the
    file; no earlier copy is touched. Would catch: a copy written over another, or a set-aside that never ends."""
    store = store_of(which, tmp_path)                                        # either side
    store.save_settings(KEPT)                                                # the person's file
    occupy(which, store, tmp_path, FIRST)                                    # the second's name is taken
    names = [store.set_aside_settings() for _ in range(8)]                   # eight more in the same second
    assert names == [f"{FIRST}-{n}" for n in range(2, 10)]                   # numbered, in order
    with pytest.raises(StoreError, match=r"settings\.json.*cannot be kept aside"):  # the tenth: refused, named
        store.set_aside_settings()
    kept = asides(which, store, tmp_path)                                    # every copy
    assert kept[FIRST] == "made-up earlier copy" and len(kept) == 9          # the first untouched; nine in all


@pytest.mark.parametrize("which", ["real", "fake"])
def test_no_settings_file_makes_no_copy(which, tmp_path):
    """A first start has no file: nothing to keep, nothing written. Would catch: an empty copy at every change."""
    store = store_of(which, tmp_path)                                        # either side
    assert store.set_aside_settings() is None and asides(which, store, tmp_path) == {}  # none
    if which == "real":                                                      # on disk
        assert not (tmp_path / "config").exists()                            # not even the folder


def test_the_copy_is_the_bytes_as_found_and_private(tmp_path):
    """A file that is not JSON (nor UTF-8) is copied byte for byte, mode 0600, the file itself untouched.
    Would catch: a copy re-encoded or re-serialised, or one other users can read."""
    folder = tmp_path / "config" / "haides"                                  # the config folder
    folder.mkdir(parents=True)                                               # as a start made it
    raw = b'{"size": 13,\n  "made_up": \xff damaged'                         # not JSON, not UTF-8
    (folder / "settings.json").write_bytes(raw)                              # the person's file
    os.chmod(folder / "settings.json", 0o644)                                # readable by others, as a hand edit may leave it
    assert SettingsStore(Env(environ(tmp_path))).set_aside_settings() == FIRST  # copied
    assert (folder / FIRST).read_bytes() == raw and (folder / "settings.json").read_bytes() == raw  # both whole
    assert stat.S_IMODE((folder / FIRST).stat().st_mode) == 0o600            # the person's only


def test_a_folder_that_refuses_the_write_raises_naming_the_file(tmp_path):
    """The config folder refuses a new file: `StoreError` naming the settings file; no copy, the file as it was.
    Would catch: a refusal swallowed, after which the whole write would replace the person's file."""
    store = SettingsStore(Env(environ(tmp_path)))                            # the real store
    store.save_settings(KEPT)                                                # the person's file
    folder = tmp_path / "config" / "haides"                                  # the config folder
    before = (folder / "settings.json").read_bytes()                         # as it is
    os.chmod(folder, 0o500)                                                  # no new file in it
    try:
        with pytest.raises(StoreError, match=r"settings\.json.*cannot be kept aside"):  # named
            store.set_aside_settings()
    finally:
        os.chmod(folder, 0o700)                                              # as the store made it
    assert sorted(p.name for p in folder.iterdir()) == ["settings.json"] and (folder / "settings.json").read_bytes() == before


def test_a_file_that_cannot_be_read_is_refused_and_nothing_is_written(tmp_path):
    """A settings file the person cannot read: `StoreError` naming it; nothing written beside it.
    Would catch: an empty copy kept, then the file replaced as if it had been kept."""
    store = SettingsStore(Env(environ(tmp_path)))                            # the real store
    store.save_settings(KEPT)                                                # the person's file
    folder = tmp_path / "config" / "haides"                                  # the config folder
    os.chmod(folder / "settings.json", 0o000)                                # unreadable
    try:
        with pytest.raises(StoreError, match=r"settings\.json.*cannot be read"):  # named
            store.set_aside_settings()
    finally:
        os.chmod(folder / "settings.json", 0o600)                            # readable again
    assert sorted(p.name for p in folder.iterdir()) == ["settings.json"]     # nothing beside it
