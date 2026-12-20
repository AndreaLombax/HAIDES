"""Contract of `adapters.log`: the file, its lines and its mode, inside `tmp_path` only; and the fake log refuses
exactly what the real one refuses (they share one check)."""
import datetime                                                              # the `at` field's form
import json                                                                  # the written lines
import stat                                                                  # the file's mode
from pathlib import Path                                                     # a path value

import pytest                                                                # parametrised refusals

from ade.adapters.env import Env                                             # a made-up environment
from ade.adapters.log import Log, LogFieldError                              # under test
from tests.fakes.log import FakeLog                                          # the same refusals
from tests.unit.test_log import REFUSED                                      # the refusals, written once


def made_up_env(root: Path) -> Env:
    """An environment whose data folder lies under the test's own folder."""
    return Env({"HOME": str(root / "home"), "XDG_DATA_HOME": str(root / "data")})  # nothing of the person's


def test_each_event_is_one_appended_json_line_in_a_private_file(tmp_path):
    """One line per event under `<data>/haides/haides.log`: `at` (UTC, ISO 8601), `kind`, then the fields; a later
    event is appended; the file is readable by the person alone. Would catch: a rewritten file, several lines
    per event, or a log other accounts can read (it holds folders and session ids)."""
    log = Log(made_up_env(tmp_path))                                         # the real log
    log.event("start", port=8123, version="1")                               # the first line
    log.event("command", path=Path("/home/user/project-1"), argv=["claude", "stop", "00000001"])  # a path, a list
    file = tmp_path / "data" / "haides" / "haides.log"                             # the app's log, in its data folder
    lines = [json.loads(line) for line in file.read_text(encoding="utf-8").splitlines()]  # every line parses
    assert [{k: v for k, v in line.items() if k != "at"} for line in lines] == [
        {"kind": "start", "port": 8123, "version": "1"},
        {"kind": "command", "path": "/home/user/project-1", "argv": ["claude", "stop", "00000001"]}]
    instants = [datetime.datetime.fromisoformat(line["at"]) for line in lines]  # parseable instants
    assert all(i.utcoffset() == datetime.timedelta(0) for i in instants) and instants[0] <= instants[1]
    assert stat.S_IMODE(file.stat().st_mode) == 0o600                        # the person's alone


@pytest.mark.parametrize("kind,fields", REFUSED)
@pytest.mark.parametrize("which", ["real", "fake"])
def test_the_fake_refuses_what_the_real_log_refuses(which, kind, fields, tmp_path):
    """Each refusal of the closed list holds for both, and a refused event leaves nothing behind.
    Would catch: a fake that lets a test log a prompt the real log would refuse."""
    log = Log(made_up_env(tmp_path)) if which == "real" else FakeLog()       # either side
    with pytest.raises(LogFieldError):                                       # refused
        log.event(kind, **fields)
    assert not (tmp_path / "data").exists() if which == "real" else log.events == []  # nothing written or kept
