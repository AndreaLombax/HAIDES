"""A fake pty that stands for Claude Code's own trust dialog, beside the plain `FakePty`: Claude Code shows it when a
line runs in a pty in a folder it does not trust (run P, 2.1.322). Its words here are made up.
"""
from __future__ import annotations

from typing import Mapping, Sequence                                         # the environment, the line

from tests.fakes.pty_bridge import FakePty                                   # every other behaviour

TRUST_SCREEN = b"Do you trust the files in this folder?\r\n> 1. Yes, proceed\r\n  2. No, exit\r\n"  # made-up, as drawn
TRUST_NO = b"made-up: the folder was not trusted\r\n"                        # what a «no» prints before it ends


class TrustPty(FakePty):
    """A fake pty that stands for Claude Code's own trust dialog: a resume line (`--resume`) opened in a folder the
    fake `claude` does not trust (`FakeClaudeCli.untrusted`) draws `TRUST_SCREEN` and waits. ↵ (`\\r`) is «yes»: the
    folder is trusted from then on, `listed` joins the fake's list (the resumed session) and the child ends with
    code 0; any other byte is «no»: `TRUST_NO`, then code 1. Every other line is a plain `FakePty`'s."""

    def __init__(self, cli, listed: "dict[str, object] | None" = None):
        """`cli`: the fake `claude` whose folders and list a «yes» changes; `listed`: the entry a «yes» lists."""
        super().__init__()                                                   # recorded as any other
        self._cli, self._listed, self._asking = cli, listed, False           # the fake; the entry; a dialog shown

    async def open(self, argv: Sequence[str], cwd: str, env: Mapping[str, str], cols: int, rows: int) -> None:
        """Opened as any other; a resume in an untrusted folder draws the dialog."""
        await super().open(argv, cwd, env, cols, rows)                       # recorded, gates waited
        self._asking = "--resume" in argv and cwd in self._cli.untrusted     # Claude Code asks
        if self._asking:                                                     # the dialog
            self.emit(TRUST_SCREEN)                                          # drawn

    def feed_pty(self, data: bytes) -> None:
        """Recorded as any other; while the dialog is shown, the first byte answers it."""
        super().feed_pty(data)                                               # recorded, or refused
        if not self._asking:                                                 # no question pending
            return                                                           # a plain write
        self._asking = False                                                 # answered once
        if bytes(data)[:1] == b"\r":                                         # yes
            self._cli.untrusted.discard(self.opened.cwd)                     # trusted from now on
            self._cli.entries = [*self._cli.entries, *([dict(self._listed)] if self._listed else [])]  # resumed
            return self.end(0)                                               # backgrounded: the child ends
        self.emit(TRUST_NO)                                                  # no
        self.end(1)                                                          # and ends
