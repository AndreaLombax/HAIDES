"""Contract of `adapters.file_manager`: `gdbus` and `xdg-open` are stand-ins in a folder that is the whole PATH, so no
file manager can open and no message reaches a bus; each stand-in records its own calls. The desktop is asked first
(`ShowItems`, the item selected in its folder); when that cannot be done, the folder is opened alone. Whether a path
is there is one `lstat`, nothing more."""
import os                                                                    # the calls `exists` may make
import threading                                                            # the reapers
import time                                                                  # the bound, measured
from pathlib import Path                                                     # what is shown

import pytest                                                                # fixtures, the typed error

from ade.adapters import spawn                                               # the reapers' name
from ade.adapters.file_manager import FileManager, FileManagerError          # under test
from tests.contract.standins import calls, standin, wait_until               # stand-in programs

HOME = "/home/user"                                                          # a made-up home
SHOW_ITEMS = ["call", "--session", "--timeout", "2", "--dest", "org.freedesktop.FileManager1",
              "--object-path", "/org/freedesktop/FileManager1", "--method",
              "org.freedesktop.FileManager1.ShowItems"]                      # `gdbus`'s arguments before the list


def no_reaper_left() -> bool:
    """True when every reaper thread has ended: each process started apart was waited for."""
    return not any(t.name == spawn.REAPER_NAME and t.is_alive() for t in threading.enumerate())


@pytest.fixture
def path_dir(tmp_path, monkeypatch):
    """A folder that is the whole PATH: only the stand-ins a test writes there can run."""
    folder = tmp_path / "bin"                                                # the stand-ins' folder
    folder.mkdir()                                                           # empty: no program at all
    monkeypatch.setenv("PATH", str(folder))                                  # restored after the test
    return folder                                                            # for the test's stand-ins


def records(tmp_path) -> "tuple[Path, Path]":
    """One record for `gdbus`, one for `xdg-open`."""
    return tmp_path / "gdbus.jsonl", tmp_path / "xdg-open.jsonl"             # apart, so each program is known


def test_the_desktop_selects_the_item_and_nothing_else_starts(path_dir, tmp_path):
    """`gdbus` answers 0: the exact line, `"item"`, and `xdg-open` never started. Would catch: a shell line, the
    path given instead of its address, another bus, a missing bound, or the folder opened as well."""
    bus, opener = records(tmp_path)                                          # both records
    standin(path_dir, "gdbus", record=bus)                                   # the desktop answers
    standin(path_dir, "xdg-open", record=opener)                             # must not be used
    assert FileManager(HOME).reveal(Path("/home/user/project/src/app.py")) == "item"
    assert [c["argv"] for c in calls(bus)] == [[*SHOW_ITEMS, "['file:///home/user/project/src/app.py']", ""]]
    assert calls(opener) == []                                               # the folder alone never opened


@pytest.mark.parametrize("name,uri", [
    ("a b.txt", "file:///home/user/x/a%20b.txt"),                            # a space
    ("100%.txt", "file:///home/user/x/100%25.txt"),                          # a percent sign
    ("café.txt", "file:///home/user/x/caf%C3%A9.txt"),                       # a letter outside ASCII
    ("it's.txt", "file:///home/user/x/it%27s.txt"),                          # a quote
    ("a\\b.txt", "file:///home/user/x/a%5Cb.txt")])                          # a backslash
def test_the_address_is_percent_encoded_inside_its_two_quotes(name, uri, path_dir, tmp_path):
    """Every unusual character is percent-encoded, so the list's text holds exactly its two quotes and `gdbus` is
    still the one asked. Would catch: a quote or a backslash that breaks the list, or a path skipped for it."""
    bus, opener = records(tmp_path)                                          # both records
    standin(path_dir, "gdbus", record=bus)                                   # the desktop answers
    standin(path_dir, "xdg-open", record=opener)                             # must not be used
    assert FileManager(HOME).reveal(Path("/home/user/x") / name) == "item"
    listed = calls(bus)[0]["argv"][-2]                                       # the list argument
    assert listed == f"['{uri}']" and listed.count("'") == 2                 # its two quotes, nothing else
    assert calls(opener) == []                                               # not the folder alone


@pytest.mark.parametrize("bus_rule", ["absent", "code 1"])
def test_no_desktop_answer_opens_the_folder_alone(bus_rule, path_dir, tmp_path):
    """No `gdbus`, or one that fails: `xdg-open <the parent folder>`, `"folder"`, reaped. Would catch: the file
    given to `xdg-open` (it would open the file), a silent nothing, or a zombie."""
    bus, opener = records(tmp_path)                                          # both records
    if bus_rule != "absent":                                                 # there, but no file manager answers
        standin(path_dir, "gdbus", record=bus, code=1, stderr="Error: no such name\n")
    standin(path_dir, "xdg-open", record=opener)                             # the folder alone
    assert FileManager(HOME).reveal(Path("/home/user/project/src/app.py")) == "folder"
    assert wait_until(lambda: [c["argv"] for c in calls(opener)] == [["/home/user/project/src"]])
    assert wait_until(no_reaper_left)                                        # the process was reaped


def test_a_desktop_that_does_not_answer_is_left_at_the_bound(path_dir, tmp_path):
    """`gdbus` hangs: the call returns within the bound (3 s, plus a margin), `--timeout 2` was asked, and the
    folder is opened alone. Would catch: a click that hangs the backend's thread with the file manager."""
    bus, opener = records(tmp_path)                                          # both records
    standin(path_dir, "gdbus", record=bus, sleep=30)                         # never answers in time
    standin(path_dir, "xdg-open", record=opener)                             # the folder alone
    began = time.monotonic()                                                 # measured, not slept on
    assert FileManager(HOME).reveal(Path("/home/user/project/notes.md")) == "folder"
    assert time.monotonic() - began < 8.0                                    # the 3 s bound, a wide margin
    assert ["--timeout", "2"] == calls(bus)[0]["argv"][2:4]                  # gdbus's own bound asked too
    assert wait_until(lambda: [c["argv"] for c in calls(opener)] == [["/home/user/project"]])


def test_nothing_to_start_is_a_typed_error(path_dir):
    """Neither program: `FileManagerError` naming `xdg-open`, never a silent nothing."""
    with pytest.raises(FileManagerError, match="xdg-open"):                  # names what is missing
        FileManager(HOME).reveal(Path("/home/user/project/notes.md"))


def test_the_home_folder_is_kept_as_given():
    """The home folder the launcher gives is a plain attribute: the use case reads `~/…` from it."""
    assert FileManager(HOME).home == HOME                                    # as given


def test_whether_a_path_is_there(tmp_path):
    """A file, a folder and a link that leads nowhere are there; a missing path is not. Would catch: a link to
    nowhere taken as missing (its target looked at), or an error raised for a missing path."""
    (tmp_path / "file.txt").write_text("x", encoding="utf-8")                # a file
    (tmp_path / "folder").mkdir()                                            # a folder
    (tmp_path / "dangling").symlink_to(tmp_path / "nowhere")                 # a link to nothing
    files = FileManager(HOME)                                                # under test
    assert [files.exists(tmp_path / n) for n in ("file.txt", "folder", "dangling", "missing")] == [
        True, True, True, False]


def test_whether_a_path_is_there_is_one_lstat_and_nothing_else(tmp_path, monkeypatch):
    """`exists` looks once (`lstat`): no `stat`, no listing, no opening, no link resolved. Would catch: a read of
    an outside path beyond the one look the rule allows."""
    seen = []                                                                # every lstat, in order
    looked = os.lstat                                                        # the real look, called through
    monkeypatch.setattr(os, "lstat", lambda path: (seen.append(str(path)), looked(path))[1])  # recorded
    for name in ("stat", "scandir", "open"):                                 # the calls it must not make
        monkeypatch.setattr(os, name, not_called)                            # each fails the test
    monkeypatch.setattr(os.path, "realpath", not_called)                     # no link resolved
    assert FileManager(HOME).exists(tmp_path / "missing") is False           # answered
    assert seen == [str(tmp_path / "missing")]                               # exactly one look


def not_called(*_args, **_kwargs):
    """Stands for a call `exists` must never make."""
    raise AssertionError("exists made a call other than one lstat")          # fails the test
