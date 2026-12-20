"""Contract of `adapters.settings_store`, only inside `tmp_path` with the app's folders pointed there; the fake runs
the same assertions wherever an in-memory store can (it shares the real store's checks)."""
import json                                                                  # files written by hand
import os                                                                    # a named pipe
import stat                                                                  # a file's mode
from pathlib import Path                                                     # folders

import pytest                                                                # parametrised sides

from ade.adapters.env import Env                                             # a made-up environment
from ade.adapters.settings_store import SettingsStore, StoreError            # under test
from tests.fakes.settings_store import FakeSettingsStore                     # the same contract, in memory

LAYOUT = {"wings": ["bar", "files"], "file": "src/app.py", "remembered": {"wings": ["bar"], "file": None},
          "collapsed": ["other-changes"], "branch_shown": False, "widths": {"bar": 280, "file": 640}}  # made up


def environ(root: Path) -> dict[str, str]:
    """The app's folders under the test's own folder; nothing of the person's."""
    return {"HOME": str(root / "home"), "XDG_CONFIG_HOME": str(root / "config"), "XDG_DATA_HOME": str(root / "data")}


def store_of(which: str, root: Path):
    """The real store over `root`, or the fake."""
    return SettingsStore(Env(environ(root))) if which == "real" else FakeSettingsStore()  # either side


def files_under(root: Path) -> list[str]:
    """Every file under `root`, relative, sorted."""
    return sorted(p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file())


def test_start_restores_what_was_left(tmp_path):
    """The layout one run saved is what the next start loads (the adapter's part), through a new store
    over the same folders; a damaged layout gives `{}` (the home state), and the next save replaces it.
    Would catch: a layout kept in memory only, written elsewhere than the data folder, or a damaged file that
    stops the window from opening."""
    SettingsStore(Env(environ(tmp_path))).save_layout(LAYOUT)                # the window as it was left
    assert SettingsStore(Env(environ(tmp_path))).load_layout() == LAYOUT     # a new start: the same value
    assert files_under(tmp_path) == ["data/haides/layout.json"]                 # in the data folder, alone
    (tmp_path / "data" / "haides" / "layout.json").write_text("{damaged", encoding="utf-8")  # a crash elsewhere
    restarted = SettingsStore(Env(environ(tmp_path)))                        # another start
    assert restarted.load_layout() == {}                                     # the home state, not an error
    restarted.save_layout({"wings": []})                                     # the next save
    assert restarted.load_layout() == {"wings": []}                          # replaces the damaged file
    (tmp_path / "data" / "haides" / "layout.json").write_text("[1, 2]", encoding="utf-8")  # another shape
    assert restarted.load_layout() == {}                                     # the home state too


@pytest.mark.parametrize("which", ["real", "fake"])
def test_a_first_start_finds_nothing_and_saved_values_come_back_as_copies(which, tmp_path):
    """Nothing stored: `{}`, `{}`, None, `[]`; then each value saved comes back equal, and changing what was
    returned changes nothing stored. Would catch: a missing file raised as an error, or a shared value."""
    store = store_of(which, tmp_path)                                        # either side
    assert (store.load_settings(), store.load_layout(), store.load_keys(), store.list_themes()) == ({}, {}, None, [])
    store.save_settings({"palette": "dark", "size": 12})                     # settings
    store.save_layout(LAYOUT)                                                # the layout
    store.write_theme("mine", {"name": "mine", "kind": "dark"})              # a palette
    store.write_theme("another", {"name": "another"})                        # another one
    loaded = store.load_settings()                                           # a copy
    loaded["palette"] = "changed"                                            # changed by a caller
    assert store.load_settings() == {"palette": "dark", "size": 12} and store.load_layout() == LAYOUT
    assert store.list_themes() == ["another", "mine"] and store.read_theme("mine") == {"name": "mine", "kind": "dark"}


@pytest.mark.parametrize("which", ["real", "fake"])
@pytest.mark.parametrize("name", ["", ".hidden", "../escape", "sub/name", "back\\slash", "nul\0", "x" * 201])
def test_a_palette_name_is_a_plain_file_name(which, name, tmp_path):
    """A name that is empty, hidden, a path or too long is refused for writing and reading; nothing is written.
    Would catch: an import named `../settings` overwriting the settings file."""
    store = store_of(which, tmp_path)                                        # either side
    with pytest.raises(StoreError, match="not a plain palette name"):        # refused
        store.write_theme(name, {"name": "x"})
    with pytest.raises(StoreError, match="not a plain palette name"):        # refused
        store.read_theme(name)
    assert files_under(tmp_path) == [] and store.list_themes() == []         # nothing written


@pytest.mark.parametrize("which", ["real", "fake"])
def test_a_missing_palette_is_named(which, tmp_path):
    """Reading a palette that was never written raises `StoreError` naming it.
    Would catch: a missing palette read as an empty one."""
    with pytest.raises(StoreError, match=r"themes/absent\.json: no such palette"):  # named
        store_of(which, tmp_path).read_theme("absent")


def test_damaged_files_of_the_app_are_named_errors(tmp_path):
    """A settings, keys or palette file that is not a JSON object raises `StoreError` naming the file (the
    layout alone falls back to the home state). Would catch: a damaged settings file silently reset to the defaults."""
    store, config = SettingsStore(Env(environ(tmp_path))), tmp_path / "config" / "haides"  # the real store
    (config / "themes").mkdir(parents=True)                                  # the folders exist
    (config / "settings.json").write_text("{not json", encoding="utf-8")     # damaged
    (config / "keys.json").write_text('["ctrl+q"]', encoding="utf-8")        # another shape
    (config / "themes" / "bad.json").write_bytes(b"\xff\xfe")                # not text
    for call, file in ((store.load_settings, "settings.json"), (store.load_keys, "keys.json"),
                       (lambda: store.read_theme("bad"), "bad.json")):       # each damaged file
        with pytest.raises(StoreError, match=file):                          # named
            call()
    (config / "keys.json").write_text('{"ctrl+q": "unfold"}', encoding="utf-8")  # a person's key map
    assert store.load_keys() == {"ctrl+q": "unfold"}                         # as stored, not checked here


def test_a_write_is_whole_or_nothing_and_private(tmp_path):
    """A value that is not JSON is refused before the file is touched: the old content stays and no temporary
    file is left; written files are the person's alone. Would catch: a crash or a bad value leaving a
    half-written settings file."""
    store = SettingsStore(Env(environ(tmp_path)))                            # the real store
    store.save_settings({"palette": "dark"})                                 # a good file
    for bad in ({"palette": {1, 2}}, {"size": float("nan")}):                # a set, a NaN: not JSON
        with pytest.raises((TypeError, ValueError)):                         # refused
            store.save_settings(bad)
    assert store.load_settings() == {"palette": "dark"}                      # the old content
    assert files_under(tmp_path) == ["config/haides/settings.json"]             # no temporary file
    assert stat.S_IMODE((tmp_path / "config" / "haides" / "settings.json").stat().st_mode) == 0o600


def test_list_themes_lists_palette_files_only(tmp_path):
    """Only `*.json` regular files, hidden and temporary ones excluded, sorted.
    Would catch: a leftover temporary file or a folder offered as a palette."""
    store, themes = SettingsStore(Env(environ(tmp_path))), tmp_path / "config" / "haides" / "themes"
    themes.mkdir(parents=True)                                               # the folder
    for name in ("b.json", "a.json", ".a.json.123.tmp", ".hidden.json", "notes.txt"):  # files of every kind
        (themes / name).write_text("{}", encoding="utf-8")
    (themes / "dir.json").mkdir()                                            # a folder with the suffix
    assert store.list_themes() == ["a", "b"]                                 # the palettes only


@pytest.mark.parametrize("which", ["real", "fake"])
def test_an_import_file_is_read_as_bounded_text(which, tmp_path):
    """The one file of an import: exactly `max_bytes` is read; one byte more, a NUL, non-UTF-8 or a missing file
    is a `StoreError` naming the path; a leading BOM is dropped. Would catch: an unbounded read of a huge file,
    or a binary file parsed as a theme."""
    cases = {"ok.json": "{\"a\": 1}".encode(), "bom.json": b"\xef\xbb\xbf{}", "big.json": b"x" * 11,
             "nul.json": b"{}\0", "latin.json": b'"caff\xe8"'}           # made-up files; the last is Latin-1
    store = store_of(which, tmp_path)                                        # either side
    for name, data in cases.items():                                         # offered the same way
        (tmp_path / name).write_bytes(data) if which == "real" else store.imports.__setitem__(str(tmp_path / name), data)
    read = lambda name: store.read_import_file(str(tmp_path / name), 10)     # a 10-byte bound
    assert (read("ok.json"), read("bom.json")) == ('{"a": 1}', "{}")         # text; the BOM dropped
    for name, reason in (("big.json", "larger than 10 bytes"), ("nul.json", "not text"),
                         ("latin.json", "not UTF-8 text"), ("absent.json", "no such file")):
        with pytest.raises(StoreError, match=f"{name}: {reason}"):           # each named
            read(name)


def test_an_import_file_that_is_not_a_regular_file_is_refused(tmp_path):
    """A folder or a named pipe is refused before it is opened. Would catch: the backend blocked for ever on a
    pipe nobody writes to."""
    os.mkfifo(tmp_path / "pipe")                                             # a named pipe
    store = SettingsStore(Env(environ(tmp_path)))                            # the real store
    for name in ("pipe", ""):                                                # the pipe; the folder itself
        with pytest.raises(StoreError, match="not a regular file"):          # refused
            store.read_import_file(str(tmp_path / name), 1024)
