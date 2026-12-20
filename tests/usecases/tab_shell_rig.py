"""What the Shell tab's use-case tests share: the shells' rig (`tests/usecases/shell_rig.py`) with the Shell tab's
shells under test, a page's socket of that tab, and the tab shown as a page's click on «Shell» sends it.

A shell of the tab and one of the drawer are both `<program> -l`: a test tells them apart by the order they were made
(`made_since`). Nothing here starts a shell of the person: every pty is the fake one.
"""
from __future__ import annotations

from ade.usecases.commands.table import PAGE_CALLER                          # a page's command
from tests.fakes.pty_bridge import FakePty                                   # records lines and bytes
from tests.usecases.shell_rig import KEYS, ShellRig, Sink                    # the shells' rig; a page's socket

__all__ = ["KEYS", "Sink", "TabShellRig"]                                    # what the tests import from here


class TabShellRig(ShellRig):
    """The backend over the fakes, as `ShellRig`, with `tabs` the Shell tab's shells."""

    def __init__(self, root, rows: int = 3, entries: "list[dict] | None" = None):
        """Build everything; nothing is read or started."""
        super().__init__(root, rows, entries)                                # the shells' rig
        self.tabs = self.backend.tab_shells                                  # the use case under test

    def made_since(self, count: int) -> "list[FakePty]":
        """The login shells among the ptys made after the first `count` (a shell's line is `<program> -l`)."""
        return [p for p in self.ptys[count:] if p.opened is not None and p.opened.argv[1:] == ("-l",)]

    async def tab_joined(self) -> "tuple[Sink, int]":
        """A page's socket of the Shell tab: its sink and its number."""
        sink = Sink()                                                        # records what it is sent
        return sink, self.tabs.join(sink)                                    # joined

    async def tab(self, value: "str | None", caller=PAGE_CALLER) -> dict:
        """The `tab` command as `caller` sends it (`value` None: the key's, no argument); the shells' turn after."""
        answer = await self.table.call("tab", {} if value is None else {"tab": value}, caller)  # the table
        await self.clock.advance(0)                                          # the pages follow
        return answer                                                        # `{ok, result}` or `{ok, error}`

    async def tab_shown(self, key: str, page_sink: "Sink | None" = None) -> "tuple[Sink | None, int | None]":
        """A page joined (unless one is given), `key` selected, «Shell» clicked: its shell started, or refused."""
        sink, page = (page_sink, None) if page_sink is not None else await self.tab_joined()  # a page is open
        await self.selected(key)                                             # the row
        await self.tab("shell")                                              # the click
        return sink, page                                                    # for the case

    def part(self) -> "dict | None":
        """The `shell_tab` part as last pushed, or None while it was never pushed."""
        return self.hub.state().get("shell_tab")                             # the Shell tab's facts
