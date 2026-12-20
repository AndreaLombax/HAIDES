"""A folder Claude Code does not trust yet. A resume run with no pty in such a folder ends with exit code 1 and the
words «Workspace not trusted. Run `claude` in <folder> once and accept the trust prompt, then retry.»; the same line
in a pty shows Claude Code's own trust dialog instead (Claude Code 2.1.322). The refusal is told here, once
(`untrusted`), and offered one act, «trust this folder and open it»: the same line run in the pane, where the person
answers the dialog. The app never answers it, never types into it, and never reads or writes a file of Claude Code's.
Pure: no I/O.
"""
from __future__ import annotations

from ade.model.state import TrustOffer                                       # what the act runs

REFUSAL = "Workspace not trusted"                                            # Claude Code's words, as it writes them
OFFER = "trust this folder and open it"                                      # the act's words, on a card or a line


def untrusted(code: int | None, text: str | None) -> bool:
    """True when a command ended with exit code 1 and Claude Code's trust refusal among its words."""
    return code == 1 and REFUSAL in (text or "")                             # both, never one alone


class NotTrusted(RuntimeError):
    """A resume refused for its folder: its words are the refusal's, as before; the offer goes apart, in the answer's
    `trust` (`usecases.commands.table`), never appended to the words."""

    def __init__(self, words: str, offer: TrustOffer):
        """`words`, as said before; `offer`, what the act runs."""
        super().__init__(words)                                              # the answer's `error`
        self.offer = offer                                                   # the answer's `trust`
