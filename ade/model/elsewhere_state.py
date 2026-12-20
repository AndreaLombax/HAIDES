"""The shape of the `elsewhere` answer: the listed sessions that are not the app's own, as
the new-session panel's last section draws them («Or open a session that runs elsewhere»). In a module of its own
(`model/state.py` takes nothing). Pure: built from values.
"""
from __future__ import annotations

from typing import TypedDict                                                 # JSON shapes

from ade.model.session import WORDS_ELSEWHERE, WORDS_YOUR_TURN, Row, state_words  # a session; its words
from ade.model.state import folder_name                                      # a folder's name, as a row writes it

OUTSIDE = "started outside the app"                                         # a background session's words, first


class ElsewhereState(TypedDict):
    """A session that runs outside the app, as drawn: `name · folder`, under it where it runs."""
    key: str                                                                 # its row's key: what `adopt` takes
    name: str                                                                # its label, else Claude Code's name, else its folder's
    folder: str                                                              # its folder as the person reads it (`~/…`)
    words: str                                                               # where it runs, and how it is now


def elsewhere_words(row: Row) -> str:
    """Where a session not own runs: «open in another terminal» for a session of a plain terminal; «started outside
    the app · » and its state's words, as the list words them, for a background one; at rest («your turn») the list
    draws no words, and neither does this section: «started outside the app» alone."""
    if row.kind == "interactive":                                            # a plain terminal's
        return WORDS_ELSEWHERE                                               # the list's own words for it
    words = state_words(row).text                                            # its state's words
    return OUTSIDE if words == WORDS_YOUR_TURN else f"{OUTSIDE} · {words}"   # started by someone else


def elsewhere_state(row: Row, shown: str) -> ElsewhereState:
    """`row` as the section draws it; `shown` is its folder as the person reads it (`usecases.sessions` learns it)."""
    return ElsewhereState(key=row.key, name=row.label or row.name or folder_name(row.cwd), folder=shown,
                          words=elsewhere_words(row))                        # drawn as it is

