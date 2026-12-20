"""The terminal use case's words and small types: what stands before `usecases.terminal.Terminal` and is read by
its callers too (the note beside a pty that is shown, what a click on it does, a pty's size before any page told one,
the bounds of a `keys` reattach, a page's sink, the refusal of `keys`). Apart from `usecases/terminal`
so that the class stays one module of its own; nothing here holds state or does I/O. Where the pane shows no pty it
says why in a card (`model/pane`): the notes that said it before became cards.
"""
from __future__ import annotations

from typing import Mapping, Protocol                                         # a page's sink

from ade.model.driving import Refusal                                        # why `keys` was refused

DEFAULT_COLS, DEFAULT_ROWS = 120, 36                                         # a pty's size before any page told one
REATTACH_SETTLE_S = 2.5                                                      # after an attach redone for `keys`: the repaint
REATTACH_MAX = 3                                                             # attaches redone for one `keys` call
RETELL_GAP_S = 0.06                                                          # `retell`: between its two resizes
NOTE_ENDED = "the attach ended · ↵ attaches again"                           # the attach process ended: its screen stays
NOTE_ALSO_ATTACHED = ("also attached in another terminal: it is drawn for whichever changed size last · click to "
                      "redraw it here")                                      # a second client
NOTE_CLICKS: Mapping[str, str] = {NOTE_ENDED: "open", NOTE_ALSO_ATTACHED: "redraw"}  # a note → what a click on it
                                                                             # does (the page reads `note_click`)


class PageSink(Protocol):
    """One open page's terminal socket, as the terminal sees it."""

    def output(self, data: bytes) -> None:
        """Bytes the pty wrote: one binary frame."""

    def frame(self, message: Mapping[str, object]) -> None:
        """One text frame: `{type: reset, n}` when a pty closes or a new one opens (the page clears its widget,
        and answers `{type: ack, n}`; no two resets share a number), `{type: owner, owner}` when the page
        gains or loses the size, `{type: size, cols, rows}` after a resize."""


class KeysRefused(RuntimeError):
    """`keys` was refused; nothing was written. `reason` is the `model.driving.Refusal`."""

    def __init__(self, reason: Refusal):
        """The message is the refusal's own text."""
        super().__init__(reason.value)                                       # what the caller reads
        self.reason = reason                                                 # for tests and the log
