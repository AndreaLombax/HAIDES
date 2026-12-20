"""The scene `start_here` (`--scene start_here`): «New session in <folder>» of a session row's menu, which starts one
more session in that row's folder in one press. Every name, id, line and folder is made up.

- Three own sessions, each finished its turn, in three folders: `GARDEN` in `garden`, `LEDGER` in `books`, `LONG` in a
  folder whose name has 30 characters (`LONG_NAME`: the menu's entry cuts it to its first 24 and `…`). `LOST` finished
  its turn in `gone`, a folder that is not on the fake disk: a start there is refused in words («the folder … cannot be
  used»), as when the folder was removed.
- The person's last choice is kept: `sonnet` and `high` (the menu's start passes it, as the panel would show it).
- The pane's pty is the fake app's stand-in; a launch line (`claude --bg …`) waits `LAUNCH_S` seconds (so that a second
  press can land while the first start is pending), then lists, from the next read on, one new session in the line's
  folder, working (`NEW_KEYS`, in the order the launches came), as Claude Code's supervisor would.

The list is read every second.
"""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder

from ade.adapters.pty_bridge import Pty                                      # the real pty adapter
from tests.fakes.app import CatPty                                           # the fake app's stand-in pty
from tests.fakes.claude_cli import FakeClaudeCli                             # replays a list

HOME = "/home/user"                                                          # the fake app's home
LONG_NAME = "made-up-folder-of-thirty-chars"                                 # 30 characters
GARDEN_DIR, BOOKS_DIR, LONG_DIR, GONE_DIR = (f"{HOME}/garden", f"{HOME}/books", f"{HOME}/{LONG_NAME}",
                                             f"{HOME}/gone")                 # the folders; the last not on disk
GARDEN, LEDGER, LONG, LOST = "0000b0e1", "0000b0e2", "0000b0e3", "0000b0e4"  # the rows' short ids
NEW_KEYS = ("0000b0f1", "0000b0f2", "0000b0f3")                              # what the launches list, in order
T = 1794996000000                                                            # a made-up start, milliseconds
LAUNCH_S = 2                                                                 # how long a launch line runs
LAUNCH = ("sh", "-c", f"sleep {LAUNCH_S}; printf 'the fake app runs no claude: a launch ends here\\r\\n'")  # code 0


def sid(key: str) -> str:
    """A row's made-up conversation id."""
    return f"6a1f0c3a-1b6f-4c52-9a0e-{int(key, 16):012x}"                   # one per short id


def listed(key: str, cwd: str, start: int, pid: int, name: str, **state) -> dict:
    """A background entry in the recorded shape: its turn finished, unless `state` says otherwise."""
    entry = {"pid": pid, "id": key, "cwd": cwd, "kind": "background", "startedAt": T + 1000 * start,
             "sessionId": sid(key), "name": name, "status": "idle", "state": "done"}  # as listed
    entry.update(state)                                                      # the case's own state
    return entry                                                             # as Claude Code wrote it


class StartPty(CatPty):
    """The fake app's stand-in, whose launch line runs `LAUNCH_S` seconds and lists one new session in its folder."""

    def __init__(self, root: Path, cli: FakeClaudeCli):
        """`cli` is the fake `claude`, whose list a launch adds to."""
        super().__init__(root)                                               # the fake app's
        self._cli = cli                                                      # what a launch changes

    async def open(self, argv, cwd, env, cols, rows) -> None:
        """A launch line: listed in `cwd` from the next read on, then the slower stand-in; else the fake app's own."""
        if "--bg" not in argv:                                               # an attach line
            return await super().open(argv, cwd, env, cols, rows)            # `cat -v`
        started = sum(1 for e in self._cli.entries if e["id"] in NEW_KEYS)   # launches so far
        key = NEW_KEYS[min(started, len(NEW_KEYS) - 1)]                      # the next new row's key
        self._cli.entries = [*self._cli.entries, listed(key, cwd, 50 + started, 7700 + started,
                                                        f"made-up started here {started + 1}", state="working",
                                                        status="busy")]      # listed at once, working
        await Pty.open(self, LAUNCH, str(self._root), env, cols, rows)       # the real adapter runs it


def prepare(adapters, root: Path) -> None:
    """The four rows, the three folders on the fake disk, the last choice, the launching pty, a read every second."""
    adapters.cli = FakeClaudeCli(entries=[listed(GARDEN, GARDEN_DIR, 10, 7611, "made-up garden notes"),
                                          listed(LEDGER, BOOKS_DIR, 9, 7612, "made-up ledger"),
                                          listed(LONG, LONG_DIR, 8, 7613, "made-up long folder"),
                                          listed(LOST, GONE_DIR, 7, 7614, "made-up lost folder")])  # in this order
    for folder in (GARDEN_DIR, BOOKS_DIR, LONG_DIR):                         # each exists; `gone` does not
        adapters.fs.add_dir(folder)                                          # on the fake disk
    adapters.new_pty = lambda: StartPty(root, adapters.cli)                  # the pane that launches
    adapters.store.settings = {"poll_visible_s": 1.0, "last_model": "sonnet", "last_effort": "high"}  # kept choice
