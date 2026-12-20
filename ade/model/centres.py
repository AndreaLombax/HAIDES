"""Each session's centre, kept while another session is selected: its tab, its open file and whether its shell's
drawer is shown. Pure: the map's rules over a tuple of `(key, Kept)` pairs, the session used longest ago first, as
`model.view` keeps `unfolded` and `picks`.

The selected session's own centre lives in the view's fields (`tab`, `file`, `shell`) and enters the map only when
the selection leaves it; recalling a session takes its entry out. A default centre (the Session tab, no file, the
drawer closed) is never kept: leaving a session with it only removes its old entry. The tab is kept as its text
(`"session"`, `"diff"`, `"shell"`), read back by `model.view` with its own guard, so this module imports no view.
Kept in the layout (`to_saved`, `from_saved`), at most `CENTRES_MAX` sessions.
"""
from __future__ import annotations

from dataclasses import dataclass, replace                                   # an entry; one with its file dropped
from typing import Mapping                                                   # the stored shape

CENTRES_MAX = 64                                                             # sessions kept; the oldest forgotten


@dataclass(frozen=True)
class Kept:
    """One session's centre as it was left."""
    tab: str = "session"                                                     # the tab's value, as `model.view.Tab`
    file: str | None = None                                                  # the open file, relative to its folder
    drawer: bool = False                                                     # the shell's drawer shown


DEFAULT = Kept()                                                             # the centre of a session never picked
Centres = tuple[tuple[str, Kept], ...]                                       # key → its centre, the oldest first


def keep(centres: Centres, key: str, kept: Kept) -> Centres:
    """`key`'s entry removed, then `kept` added last (the session used last) unless it is the default centre;
    bounded by `CENTRES_MAX`, the session used longest ago forgotten."""
    others = tuple((k, c) for k, c in centres if k != key)                   # the old entry goes, whatever it was
    if kept == DEFAULT:                                                      # nothing to bring back
        return others                                                        # not kept
    return (*others, (key, kept))[-CENTRES_MAX:]                             # last; past the bound the oldest goes


def recall(centres: Centres, key: str) -> tuple[Kept, Centres]:
    """`key`'s centre (the default when none is kept) and the map with its entry taken out: a selected session's
    centre is the view's own."""
    found = dict(centres).get(key, DEFAULT)                                  # kept, or the default
    return found, drop(centres, key)                                         # out of the map


def drop(centres: Centres, key: str) -> Centres:
    """The map without `key`'s entry (none there: the same map)."""
    return tuple((k, c) for k, c in centres if k != key)                     # the others, in their order


def drop_file(centres: Centres, key: str) -> Centres:
    """`key`'s kept file dropped (its Files show another worktree now: the file belongs to the old one); an entry
    left with the default centre goes, the others keep their place."""
    kept = dict(centres).get(key)                                            # its entry, if any
    if kept is None or kept.file is None:                                    # nothing to drop
        return centres                                                       # the same map
    left = replace(kept, file=None)                                          # the tab and the drawer stay
    return tuple((k, left if k == key else c) for k, c in centres if k != key or left != DEFAULT)  # in its place


def to_saved(centres: Centres, picked: frozenset[str]) -> list[dict[str, object]]:
    """The map as plain JSON for the layout, the oldest first. A session whose Files show a picked worktree keeps
    no file (the layout keeps no pick: the file would be read in another folder after a start); an entry left with
    the default centre is not written."""
    saved = []                                                               # the entries written
    for key, kept in centres:                                                # in their order
        file = None if key in picked else kept.file                          # no file of a picked worktree
        if Kept(kept.tab, file, kept.drawer) != DEFAULT:                     # something left to bring back
            saved.append({"key": key, "tab": kept.tab, "file": file, "drawer": kept.drawer})  # the stored shape
    return saved                                                             # for `model.view.to_layout`


def from_saved(value: object) -> Centres:
    """The map a layout holds; anything that is not a list is none. An entry that is not an object, or whose key is
    not a non-empty text, is dropped alone; a field of another shape takes its default (a tab not a text: the
    Session tab; a file not a non-empty text: none; a drawer not `true`: closed). A key written twice keeps its
    last entry, in the last place; a default entry is not kept; bounded as `keep`."""
    if not isinstance(value, list):                                          # absent, or another shape
        return ()                                                            # nothing kept
    centres: Centres = ()                                                    # built entry by entry
    for entry in value:                                                      # the oldest first
        if not isinstance(entry, Mapping) or not _text(entry.get("key")):    # damaged
            continue                                                         # dropped alone
        tab = entry.get("tab") if _text(entry.get("tab")) else DEFAULT.tab   # the tab as text
        centres = keep(centres, entry["key"], Kept(tab, _text(entry.get("file")), entry.get("drawer") is True))
    return centres                                                           # for `model.view.from_layout`


def _text(value: object) -> str | None:
    """A non-empty string, else None."""
    return value if isinstance(value, str) and value else None              # anything else: absent
