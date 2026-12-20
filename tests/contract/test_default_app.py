"""Contract of `adapters.default_app`: `xdg-open` is a stand-in in a folder that is the whole PATH, so no program of
the desktop can open anything; the stand-in records its own calls. A plain file is handed to it as one absolute
argument; a text file that can run (a script) opens too; a folder, a FIFO, a program that is not text and a launcher
are refused before anything starts. The opener's answer is read within its bound: a failure is said in words that
carry its code, an opener still running at the bound counts as opened and is reaped later."""
import os                                                                    # a FIFO, the execute bit
import threading                                                            # the reapers
import time                                                                  # the bound, measured
from pathlib import Path                                                     # what is opened

import pytest                                                                # fixtures, the typed error

from ade.adapters import spawn                                               # the reapers' name
from ade.adapters import default_app                                       # its bound; `os` as it calls it
from ade.adapters.default_app import FOLDER, PROGRAM, SPECIAL, DefaultApp, DefaultAppError  # under test
from tests.contract.standins import calls, standin, wait_until               # stand-in programs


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


@pytest.fixture
def opener(path_dir, tmp_path) -> Path:
    """The stand-in `xdg-open`, recording each call; its record."""
    record = tmp_path / "xdg-open.jsonl"                                     # one line per call
    standin(path_dir, "xdg-open", record=record)                             # answers 0 at once
    return record                                                            # read by the test


def plain(folder: Path, name: str, content: bytes = b"made-up\n", mode: int = 0o644) -> Path:
    """A file named `name` in `folder` holding `content`, readable, with `mode` (no execute bit by default)."""
    path = folder / name                                                     # where it lies
    path.write_bytes(content)                                                # a line, by default
    path.chmod(mode)                                                         # no execute bit for anyone, by default
    return path                                                              # absolute


BINARY = b"\x7fELF\x02\x01\x01\x00made-up"                                  # a NUL byte among the first: not text


@pytest.mark.parametrize("name", ["notes.md", "a b.txt", "it's.txt", "café:12.txt", "-n.txt"])
def test_a_plain_file_is_handed_to_the_opener_as_one_absolute_argument(name, opener, tmp_path):
    """One call, its one argument the absolute path as given, reaped. Would catch: a shell line, a name split at a
    space or a quote, a name read as an option, a relative path, or a zombie."""
    path = plain(tmp_path, name)                                             # a plain file
    assert DefaultApp().open(path) is None                                   # started, not waited for
    assert wait_until(lambda: [c["argv"] for c in calls(opener)] == [[str(path)]])  # exactly one argument
    assert wait_until(no_reaper_left)                                        # the process was reaped


def test_a_link_to_a_plain_file_is_opened(opener, tmp_path):
    """The one `stat` follows a link: a link to a plain file is a plain file (the use case hands the resolved path
    anyway). Would catch: a link refused for being a link."""
    target = plain(tmp_path, "target.md")                                    # the file
    (tmp_path / "link.md").symlink_to(target)                                # a link to it
    DefaultApp().open(tmp_path / "link.md")                                  # opened
    assert wait_until(lambda: len(calls(opener)) == 1)                       # one call


def refused(path: Path) -> str:
    """The reason `open` gave, asserting it raised."""
    with pytest.raises(DefaultAppError) as raised:                           # the typed error
        DefaultApp().open(path)                                              # refused
    return str(raised.value)                                                 # its words


def test_a_folder_a_fifo_a_program_and_a_launcher_start_nothing(opener, tmp_path):
    """Each refused with its one reason, and the opener never started. Would catch: a folder handed to the opener (the
    file manager's job), a FIFO that hangs it, an executable that is not text or a launcher run by the desktop. (Its
    two executables hold a NUL byte: an executable text file opens, `test_a_755_text_file_opens`.)"""
    (tmp_path / "folder").mkdir()                                            # a folder
    os.mkfifo(tmp_path / "pipe")                                             # a FIFO
    program = plain(tmp_path, "run.sh", BINARY, 0o744)                       # not text, executable by its owner
    other = plain(tmp_path, "tool", BINARY, 0o645)                           # not text, executable by others only
    found = [refused(tmp_path / "folder"), refused(tmp_path / "pipe"), refused(program), refused(other),
             refused(plain(tmp_path, "x.desktop")), refused(plain(tmp_path, "Y.DESKTOP"))]  # each refused
    assert found == [FOLDER, SPECIAL, PROGRAM, PROGRAM, PROGRAM, PROGRAM]    # one reason each
    assert calls(opener) == []                                               # nothing started


def test_a_link_to_a_program_is_refused(opener, tmp_path):
    """The `stat` follows the link to what it names. Would catch: a link that dodges the program rule."""
    program = plain(tmp_path, "run", BINARY, 0o755)                          # a program, not text
    (tmp_path / "notes.md").symlink_to(program)                              # named as a note
    assert refused(tmp_path / "notes.md") == PROGRAM                         # refused all the same
    assert calls(opener) == []                                               # nothing started


def test_a_755_text_file_opens(opener, tmp_path):
    """A script that can run is text: it opens in whatever the desktop opens its type with (the person's two hooks,
    13 Dec). An empty executable file is text too. Would catch: every file with an execute bit refused."""
    script = plain(tmp_path, "hook.py", b"#!/usr/bin/env python3\nprint('made-up')\n", 0o755)  # a script
    empty = plain(tmp_path, "empty.sh", b"", 0o700)                          # nothing in it: text
    DefaultApp().open(script)                                                # opened
    DefaultApp().open(empty)                                                 # opened
    assert wait_until(lambda: [c["argv"] for c in calls(opener)] == [[str(script)], [str(empty)]])  # both started


def test_a_644_binary_opens(opener, tmp_path):
    """A file no one can run is never read: its bytes do not matter. Would catch: the NUL rule applied to every file."""
    image = plain(tmp_path, "picture.png", BINARY)                           # not text, no execute bit
    DefaultApp().open(image)                                                 # opened
    assert wait_until(lambda: [c["argv"] for c in calls(opener)] == [[str(image)]])  # started


def test_a_file_with_no_execute_bit_is_never_opened_for_reading(opener, tmp_path, monkeypatch):
    """Only a file with an execute bit is read. Would catch: every file read before it opens."""
    seen: list[str] = []                                                     # every path the module opens
    real = os.open                                                           # the system's call
    monkeypatch.setattr(default_app.os, "open", lambda p, *a, **k: (seen.append(str(p)), real(p, *a, **k))[1])
    note = plain(tmp_path, "notes.md")                                       # no execute bit
    DefaultApp().open(note)                                                  # opened
    assert wait_until(lambda: len(calls(opener)) == 1)                       # started
    assert str(note) not in seen                                             # never opened for reading


def test_a_file_swapped_for_a_fifo_after_the_stat_is_refused_without_blocking(opener, tmp_path, monkeypatch):
    """The read opens without blocking and looks again at what it opened: a FIFO that the `stat` saw as a regular
    executable file is refused as special. Would catch: a read that waits forever on a FIFO."""
    pipe = tmp_path / "swapped"                                              # a FIFO, executable
    os.mkfifo(pipe, 0o755)                                                   # nobody writes into it
    real = os.stat                                                           # the system's call
    fake = os.stat_result((0o100755,) + tuple(real(pipe))[1:])               # what a regular file's stat would say
    monkeypatch.setattr(default_app.os, "stat", lambda p, *a, **k: fake if str(p) == str(pipe) else real(p, *a, **k))
    assert refused(pipe) == SPECIAL                                          # looked at again: not regular
    assert calls(opener) == []                                               # nothing started


def test_a_path_that_is_not_there_is_a_typed_error(opener, tmp_path):
    """Gone between the check and the call: the system's words, nothing started."""
    assert refused(tmp_path / "gone.md") == "No such file or directory"      # the system's words
    assert calls(opener) == []                                               # nothing started


def test_no_opener_is_a_typed_error(path_dir, tmp_path):
    """No `xdg-open` on the PATH: `DefaultAppError` naming it, never a silent nothing."""
    with pytest.raises(DefaultAppError, match="xdg-open"):                   # names what is missing
        DefaultApp().open(plain(tmp_path, "notes.md"))                       # a plain file, no opener


def test_an_opener_that_fails_is_said_with_its_code(path_dir, tmp_path):
    """`xdg-open` answering 4 after 0.1 s (no program for the type, as measured on 13 Dec): `DefaultAppError` whose
    words carry the code and the manual's meaning. Would catch: a failed opener that the app says nothing of."""
    standin(path_dir, "xdg-open", sleep=0.1, code=4)                         # «the action failed»
    with pytest.raises(DefaultAppError) as raised:                           # said
        DefaultApp().open(plain(tmp_path, "notes.md"))                       # a plain file
    assert str(raised.value) == "no program opened it: xdg-open answered 4 (the action failed)"


@pytest.mark.parametrize("code, words", [(1, " (error in command line syntax)"), (2, " (the file does not exist)"),
                                         (3, " (a required tool could not be found)"), (4, " (the action failed)"),
                                         (7, "")])
def test_the_answers_words_follow_the_manual(code, words):
    """`man xdg-open`, EXIT CODES: 1–4 carry their meaning; another code is the number alone."""
    assert default_app.unopened(code) == f"no program opened it: xdg-open answered {code}{words}"


def test_an_opener_that_answers_0_after_a_second_has_opened(path_dir, opener, tmp_path):
    """The answer is waited for (not the bound): 0 after 1 s is opened, and the call returned once it came. Would
    catch: an answer never read (the call returning at once)."""
    standin(path_dir, "xdg-open", record=opener, sleep=1.0)                 # answers 0 after a second
    start = time.monotonic()                                                 # the call's start
    assert DefaultApp().open(plain(tmp_path, "notes.md")) is None            # opened
    took = time.monotonic() - start                                          # how long it waited
    assert took >= 1.0, took                                                 # the answer was waited for
    assert took < default_app.WAIT_S + 0.5, took                             # and came within the bound
    assert len(calls(opener)) == 1                                           # one call


@pytest.mark.timing
def test_an_opener_still_running_at_the_bound_has_opened_and_is_reaped(path_dir, opener, tmp_path):
    """A desktop whose opener stays in the foreground (it sleeps 6 s): the call returns «opened» within the bound and
    half a second, and the child is reaped afterwards. Would catch: a call that blocks until the opener ends, or a
    zombie left behind."""
    standin(path_dir, "xdg-open", record=opener, sleep=6.0)                 # still running at the bound
    start = time.monotonic()                                                 # the call's start
    assert DefaultApp().open(plain(tmp_path, "notes.md")) is None            # opened
    assert time.monotonic() - start < default_app.WAIT_S + 0.5               # the bound held
    assert wait_until(no_reaper_left, 15.0)                                  # reaped once it ended
