"""What the shell's use-case tests share: the rig of `tests/usecases/rig.py` with its shells, a page's
shell socket that records what it is sent, and the shells' own ptys picked out of every pty the backend made (a shell
is opened as `<program> -l`; the terminal's attach and a launch never are).

Nothing here starts a shell of the person: the program is the fake environment's made-up path, never run, and every
pty is the fake one.
"""
from __future__ import annotations

from pathlib import Path                                                     # the test's folder

from ade.model.view import select                                            # the list's selection
from tests.fakes.pty_bridge import FakePty                                   # records lines and bytes
from tests.usecases.rig import Rig, entry                                    # the real wiring over the fakes

KEYS = tuple(f"{n:08x}" for n in range(1, 15))                               # fourteen background rows: 00000001 …


class Sink:
    """A page's shell socket as the shells see it: every frame and every chunk of bytes, in order."""

    def __init__(self):
        """Nothing received."""
        self.got: list[tuple[str, object]] = []                              # ("frame", dict) or ("bytes", bytes)

    def output(self, data: bytes) -> None:
        """A binary frame: bytes of the shown shell."""
        self.got.append(("bytes", bytes(data)))                              # kept in order

    def frame(self, message) -> None:
        """A text frame of the backend."""
        self.got.append(("frame", dict(message)))                            # kept in order

    def frames(self, kind: str) -> list[dict]:
        """Every text frame of one type, in order."""
        return [m for what, m in self.got if what == "frame" and m.get("type") == kind]  # filtered

    def text(self) -> bytes:
        """Every byte received, joined."""
        return b"".join(m for what, m in self.got if what == "bytes")        # in order


class ShellRig(Rig):
    """The backend over the fakes, with `rows` background rows listed in a folder the fake disk has. `next_pty`, when
    set, is the kind of the next pty made (a pty that cannot start), once."""

    def __init__(self, root: Path, rows: int = 3, entries: "list[dict] | None" = None):
        """Build everything; nothing is read or started."""
        self.next_pty: "type | None" = None                                  # the usual fake
        super().__init__(root, entries if entries is not None else [entry(k) for k in KEYS[:rows]])  # the list
        self.shells = self.backend.shells                                    # the use case under test

    def _new_pty(self) -> FakePty:
        """One unopened pty, kept: of `next_pty`'s kind once when set, else the fake."""
        kind, self.next_pty = self.next_pty or FakePty, None                 # once
        pty = kind()                                                         # records its line and bytes
        self.ptys.append(pty)                                                # in order
        return pty                                                           # to whoever asked

    def shell_ptys(self) -> "list[FakePty]":
        """The ptys opened for a shell, in order (`<program> -l`)."""
        return [p for p in self.ptys if p.opened is not None and p.opened.argv[1:] == ("-l",)]  # a login shell

    async def selected(self, key: str) -> None:
        """Read the list, select `key` as the page's list does (no explicit open), and let the shells follow."""
        await self.sessions.poll_once()                                      # listed
        self.hub.apply(lambda view: select(view, key))                       # selected
        await self.clock.advance(0)                                          # the shells' turn after the push

    async def joined(self) -> "tuple[Sink, int]":
        """A page's shell socket: its sink and its number."""
        sink = Sink()                                                        # records what it is sent
        return sink, self.shells.join(sink)                                  # joined

    async def shown(self, key: str, page_sink: "Sink | None" = None) -> "tuple[Sink | None, int | None]":
        """A page joined (unless one is given), `key` selected, the drawer shown by the person: its shell started."""
        sink, page = (page_sink, None) if page_sink is not None else await self.joined()  # a page is open
        await self.selected(key)                                             # the row
        await self.shells.show(True)                                         # the `shell` command
        await self.clock.advance(0)                                          # the pages follow
        return sink, page                                                    # for the case
