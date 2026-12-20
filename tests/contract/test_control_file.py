"""Contract of `adapters.control_file`, only inside `tmp_path` with the app's folders pointed there: the file
is written with the backend's pid, read back, removed; its mode and its folder's; a damaged file reads as none. The
fake (`tests/fakes/control_file.py`) runs the same assertions wherever an in-memory file can.
"""
import json                                                                  # the file as written, and damaged by hand
import os                                                                    # this process's pid
import stat                                                                  # a file's mode
from pathlib import Path                                                     # folders

import pytest                                                                # parametrised sides and damages

from ade.adapters.control_file import FILE_MODE, FILE_NAME, ControlFile, ControlInfo  # under test
from ade.adapters.env import Env                                             # a made-up environment
from tests.fakes.control_file import FakeControlFile                         # the same contract, in memory

ADDRESS, TOKEN = "http://127.0.0.1:4321", "made-up-token"                    # what a backend would write


def environ(root: Path, runtime: bool = True) -> dict[str, str]:
    """The app's folders under the test's own folder: a runtime folder unless told otherwise; nothing of the person's."""
    base = {"HOME": str(root / "home"), "XDG_DATA_HOME": str(root / "data")}  # the data folder: the fallback
    return {**base, "XDG_RUNTIME_DIR": str(root / "run")} if runtime else base  # the file's two places


def control_of(which: str, root: Path):
    """The real control file over `root`, or the fake with this process's pid."""
    env = Env(environ(root))                                                 # the folders under the test's own
    return ControlFile(env) if which == "real" else FakeControlFile(env)     # either side


@pytest.mark.parametrize("which", ["real", "fake"])
def test_written_read_and_removed(which, tmp_path):
    """What a client needs comes back as written, with the writing process's pid; once removed there is none, and a
    second remove is fine. Would catch: a file that keeps another pid (a dead backend read as alive), or an end
    that fails because the file is already gone."""
    control = control_of(which, tmp_path)                                    # either side
    assert control.read() is None                                            # nothing written yet
    control.write(ADDRESS, TOKEN)                                            # the backend serves
    assert control.read() == ControlInfo(address=ADDRESS, token=TOKEN, pid=os.getpid())  # as written, this pid
    control.remove()                                                         # the backend ends
    assert control.read() is None                                            # gone
    control.remove()                                                         # a missing file is fine


def test_the_file_its_place_and_its_mode(tmp_path):
    """Under `$XDG_RUNTIME_DIR/ade`, mode 0600 in a folder of mode 0700, holding the address, the token and the pid
    and nothing else; without the variable, under the data folder. Would catch: a file other accounts can read (it
    holds the token), a folder others can list, or a file that carries more than a client needs."""
    ControlFile(Env(environ(tmp_path))).write(ADDRESS, TOKEN)                # the usual place
    path = tmp_path / "run" / "haides" / FILE_NAME                              # under the runtime folder
    assert json.loads(path.read_text(encoding="utf-8")) == {"address": ADDRESS, "token": TOKEN, "pid": os.getpid()}
    assert stat.S_IMODE(path.stat().st_mode) == FILE_MODE == 0o600           # the person's alone
    assert stat.S_IMODE(path.parent.stat().st_mode) == 0o700                 # its folder too
    assert sorted(p.name for p in path.parent.iterdir()) == [FILE_NAME]      # no temporary file left beside it
    ControlFile(Env(environ(tmp_path, runtime=False))).write(ADDRESS, TOKEN)  # no runtime folder
    assert (tmp_path / "data" / "haides" / FILE_NAME).is_file()                 # the data folder takes it


def test_a_later_write_replaces_the_file_whole(tmp_path):
    """A second backend's write (a new port, a new token) replaces the file whole, still mode 0600. Would catch: a
    file appended to, or one that keeps the first token."""
    control = ControlFile(Env(environ(tmp_path)))                            # the real one
    control.write(ADDRESS, TOKEN)                                            # a first backend
    control.write("http://127.0.0.1:5555", "another-token")                  # a later one
    assert control.read() == ControlInfo("http://127.0.0.1:5555", "another-token", os.getpid())  # the later one
    assert stat.S_IMODE((tmp_path / "run" / "haides" / FILE_NAME).stat().st_mode) == 0o600  # still private


def test_remove_leaves_another_backends_file(tmp_path):
    """The end of one backend removes its own file only: a file another live backend wrote since stays. Would
    catch: a backend whose end makes a second one unreachable by `ade`."""
    path = tmp_path / "run" / "haides" / FILE_NAME                              # where both would write
    ControlFile(Env(environ(tmp_path))).write(ADDRESS, TOKEN)                # this process's file
    other = {"address": "http://127.0.0.1:5555", "token": "another-token", "pid": os.getpid() + 1}  # another's
    path.write_text(json.dumps(other), encoding="utf-8")                     # written over it by the other backend
    ControlFile(Env(environ(tmp_path))).remove()                             # this backend ends
    assert json.loads(path.read_text(encoding="utf-8")) == other             # the other's file stays


DAMAGED = [                                                                  # (what the file holds, why it is no file)
    ("not json {", "not JSON"),
    ("[]", "not an object"),
    (json.dumps({"address": ADDRESS, "pid": 4242}), "no token"),
    (json.dumps({"address": ADDRESS, "token": "", "pid": 4242}), "an empty token"),
    (json.dumps({"address": ADDRESS, "token": TOKEN, "pid": "4242"}), "a pid as text"),
    (json.dumps({"address": ADDRESS, "token": TOKEN, "pid": True}), "a pid that is a boolean"),
    (json.dumps({"address": ADDRESS, "token": TOKEN, "pid": 0}), "no process"),
    (json.dumps({"address": "http://evil.example:4321", "token": TOKEN, "pid": 4242}), "not the loopback"),
    (json.dumps({"address": "http://127.0.0.1:99999", "token": TOKEN, "pid": 4242}), "no such port"),
    (json.dumps({"address": "http://127.0.0.1:4321/x", "token": TOKEN, "pid": 4242}), "more than an address"),
    (json.dumps({"address": ADDRESS, "token": TOKEN, "pid": 4242, "secret": "s"}), "more than a client needs"),
]


@pytest.mark.parametrize("text,why", DAMAGED, ids=[why for _text, why in DAMAGED])
def test_a_damaged_file_reads_as_none(text, why, tmp_path):
    """A file that does not parse, or holds another shape, is no file: `read` answers None and never raises.
    Would catch: a client that posts its token to an address the file was made to name, or crashes on it."""
    path = tmp_path / "run" / "haides" / FILE_NAME                              # where the backend writes
    path.parent.mkdir(parents=True)                                          # the folder exists
    path.write_text(text, encoding="utf-8")                                  # damaged by hand
    assert ControlFile(Env(environ(tmp_path))).read() is None, why           # no backend found through it


def test_the_fake_reads_none_when_damaged(tmp_path):
    """The fake can hold a damaged file too, so a client's test sees the same None. Would catch: a fake that only
    ever holds a good file, so the client's damaged case is never run."""
    fake = FakeControlFile(Env(environ(tmp_path)))                           # in memory
    fake.write(ADDRESS, TOKEN)                                               # a good file
    fake.damage()                                                            # then damaged
    assert fake.read() is None                                               # read as none
