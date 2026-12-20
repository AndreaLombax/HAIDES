"""The scene `dots` (`--scene dots`): one row for each kind of dot the list
draws, made up, so that each row's words, dot, colour and hover can be read on the page.

- `APPROVAL` needs approval (blocked, waiting, a permission prompt): orange, «1 needs you».
- `BUSY` works (working, busy, a pid): green.
- `IDLE` was interrupted with Esc, or just woken (working, idle, a pid): «your turn», dim, after `BUSY`.
- `DONE` finished its turn (done, idle, a pid): «your turn», dim.
- `STOPPED` is not running (stopped, no pid): dim, its name dimmed.
- `ELSEWHERE` is open in another terminal (interactive): the hollow dot, dim.

The list is read every second. Every name and path is made up; the entries are in the recorded shape (Claude Code
2.1.322).
"""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder

HOME = "/home/user"                                                          # the fake app's home (FIXTURE_HOME)
FOLDER = f"{HOME}/dots"                                                      # every row's folder
APPROVAL, BUSY, IDLE, DONE, STOPPED = "00000031", "00000032", "00000033", "00000034", "00000035"  # the rows' keys
ELSEWHERE_SID = "00000000-0000-4000-8000-000000000036"                       # the interactive row's conversation
ELSEWHERE = f"sid:{ELSEWHERE_SID}"                                           # its key
STARTED = {APPROVAL: 5, BUSY: 4, IDLE: 3, DONE: 2, STOPPED: 1}               # seconds after the first start, newest
                                                                             # first: the order by group, by start


def _background(key: str, name: str, state: str, status: str | None, pid: int | None, **fields) -> dict:
    """A background entry in the recorded shape; `status` or `pid` None: the field left out."""
    sid = f"00000000-0000-4000-8000-{int(key, 16):012x}"                     # its conversation, made up
    entry = {"pid": pid, "id": key, "cwd": FOLDER, "kind": "background",      # the fixture's field order
             "startedAt": 1794900000000 + 1000 * STARTED[key], "sessionId": sid,  # when it started
             "name": name, "status": status, "state": state, **fields}       # its raw values
    return {k: v for k, v in entry.items() if v is not None}                 # the left-out fields absent


def entries() -> list[dict]:
    """The six rows as `claude agents --json --all` lists them."""
    return [_background(APPROVAL, "made-up needs approval", "blocked", "waiting", 7031,
                        waitingFor="permission prompt"),                     # orange
            _background(BUSY, "made-up working busy", "working", "busy", 7032),  # green
            _background(IDLE, "made-up working idle", "working", "idle", 7033),  # interrupted: your turn
            _background(DONE, "made-up done", "done", "idle", 7034),         # finished: your turn
            _background(STOPPED, "made-up stopped", "stopped", None, None),  # not running
            {"pid": 7036, "cwd": FOLDER, "kind": "interactive", "startedAt": 1794899000000,
             "sessionId": ELSEWHERE_SID}]                                    # open in another terminal


def prepare(adapters, root: Path) -> None:
    """The six rows, their folder on the fake disk, and a read of the list every second."""
    adapters.cli.entries = entries()                                         # what every read of the list says
    adapters.fs.add_dir(FOLDER)                                              # the folder exists
    adapters.store.settings = {"poll_visible_s": 1.0}                        # a push every second
