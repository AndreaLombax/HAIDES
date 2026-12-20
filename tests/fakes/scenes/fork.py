"""The scene `fork` (`--scene fork`): `/fork` typed in an own session's pane makes a fork that joins the list as
`General - Fork`. Every name, id, folder and file is made up.

- Two own sessions, both running: `PARENT` named `General` in `GARDEN`, and `LEDGER` in `BOOKS`.
- Two sessions run elsewhere from the start: `OLD`, an earlier fork of `PARENT` (`General ⑂`, its job file names
  `PARENT`; it existed before the app started, so it stays elsewhere), and `ERRANDS`, a stranger in `BOOKS`.
- The pane's pty is the fake app's stand-in (`cat -v`) that also watches the person's keys on their way: `/fork`
  then Enter typed while it shows `PARENT` lists, from the next read on, `FORK` (`General ⑂`, in `GARDEN`, waiting on
  a permission prompt, its job file naming `PARENT`) and, at the same moment, `STRAY` (`Errands ⑂`, its job file
  naming `ERRANDS`: someone forked the stranger in another terminal).
- The fakes' claim policy names every session but the two own ones a stranger, so that only the fork's claim can make
  `FORK` own; the scene gives the composition its own fake job files (`adapters.forks`).

The list is read every second.
"""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder

from tests.fakes.app import CatPty                                           # the fake app's stand-in pty
from tests.fakes.claude_cli import FakeClaudeCli                             # replays a list
from tests.fakes.fork_source import FakeForkSource                           # the forks' job files
from tests.fakes.own import all_but                                          # the fakes' claim policy

HOME = "/home/user"                                                          # the fake app's home
GARDEN, BOOKS = f"{HOME}/garden", f"{HOME}/books"                            # two folders on the fake disk
PARENT, LEDGER, OLD, ERRANDS, FORK, STRAY = ("0000f0a1", "0000f0a2", "0000f0a3", "0000f0b1", "0000f0c1",
                                             "0000f0c2")                     # the rows' short ids
T = 1794995000000                                                            # a made-up start, milliseconds
TYPED = b"/fork\r"                                                           # the person's command, then Enter
WAITS = {"state": "blocked", "status": "waiting", "waitingFor": "permission prompt"}  # needs the person
FORKED = "⑂"                                                            # Claude Code's fork mark


def sid(key: str) -> str:
    """A row's made-up conversation id."""
    return f"6a1f0c3a-1b6f-4c52-9a0e-{int(key, 16):012x}"                   # one per short id


def listed(key: str, cwd: str, start: int, pid: "int | None", name: str, **state) -> dict:
    """A background entry in the recorded shape (done, unless `state` says otherwise)."""
    entry = {"pid": pid, "id": key, "cwd": cwd, "kind": "background", "startedAt": T + 1000 * start,
             "sessionId": sid(key), "name": name, "status": "idle", "state": "done"}  # as listed
    entry.update(state)                                                      # the case's own state
    return {k: v for k, v in entry.items() if v is not None}                 # no process: no `pid`


ARRIVING = (listed(FORK, GARDEN, 40, 7615, f"General {FORKED}", **WAITS),    # the fork typed in `PARENT`
            listed(STRAY, BOOKS, 41, 7616, f"Errands {FORKED}"))             # and the stranger's, at once


class ForkPty(CatPty):
    """The fake app's stand-in, which lists `FORK` and `STRAY` once `TYPED` reached it while it shows `PARENT`."""

    def __init__(self, root: Path, cli: FakeClaudeCli, forks: FakeForkSource):
        """`cli` is the fake `claude`, whose list the fork adds to; `forks` its job files."""
        super().__init__(root)                                               # the fake app's
        self._cli, self._forks, self._typed, self._parent = cli, forks, b"", False  # what it changes; what it saw

    async def open(self, argv, cwd, env, cols, rows) -> None:
        """As the fake app's stand-in; remembered: whether the line attaches `PARENT`."""
        self._parent = sid(PARENT) in argv or PARENT in argv                 # the parent's pane
        await super().open(argv, cwd, env, cols, rows)                       # `cat -v`

    def feed_pty(self, data: bytes) -> None:
        """The person's bytes, written as the real adapter writes them; `TYPED` in `PARENT`'s pane forks it once."""
        self._typed = (self._typed + bytes(data))[-64:]                      # the last keys
        if self._parent and TYPED in self._typed and not any(e.get("id") == FORK for e in self._cli.entries):
            self._forks.parents.update({FORK: sid(PARENT), STRAY: sid(ERRANDS)})  # their job files first
            self._cli.entries = [*self._cli.entries, *ARRIVING]              # listed from the next read on
        super().feed_pty(data)                                               # the one write, unchanged


def prepare(adapters, root: Path) -> None:
    """The four rows, the folders, the strangers, the job file of `OLD`, the pane that forks, a read every second."""
    adapters.cli = FakeClaudeCli(entries=[listed(PARENT, GARDEN, 10, 7611, "General"),
                                          listed(LEDGER, BOOKS, 5, 7612, "made-up ledger"),
                                          listed(OLD, GARDEN, 20, None, f"General {FORKED}"),
                                          listed(ERRANDS, BOOKS, 30, 7614, "Errands")])  # as listed at the start
    for folder in (GARDEN, BOOKS):                                           # each exists
        adapters.fs.add_dir(folder)                                          # on the fake disk
    adapters.claim = all_but([OLD, ERRANDS, FORK, STRAY])                    # only `PARENT` and `LEDGER` are own
    adapters.forks = FakeForkSource({OLD: sid(PARENT)})                      # the old fork's file names `PARENT`
    adapters.new_pty = lambda: ForkPty(root, adapters.cli, adapters.forks)   # the pane that forks
    adapters.store.settings = {"poll_visible_s": 1.0}                        # a push every second
