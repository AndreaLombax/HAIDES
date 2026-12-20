"""The file pane's one rule («Opening a changed file shows its diff; opening any other shows it read-only»):
which mode a file opens in. One home for the three ways a file reaches the pane: `open-file` (`commands/arrange`),
a Shift+click on a path (`usecases/links`) and a file left open at the last start (`launcher.start`), so that
the rule has one copy. The edge peek's right edge reads the same facts
for the file the last fold put away (`folded_file`, the command `folded-file`).
"""
from __future__ import annotations

from ade.model.filekind import file_kind                                     # the head's glyph, by the name
from ade.model.state import FilePaneState                                    # what the pane is told
from ade.model.view import View, open_file                                   # the shared view's transition
from ade.usecases.view import ViewHub                                        # the view, the pushed Diff tab


def pane_for(hub: ViewHub, path: str) -> FilePaneState:
    """`panels.file` for `path` (relative to the selected session's checkout): `diff` when the pushed Diff tab lists
    it, in either group, else `text`; and its kind (`model.filekind`), which the pane's head draws."""
    diff = hub.state()["panels"]["diff"] or {"first": [], "second": []}      # the Diff tab as pushed
    changed = any(f["path"] == path for f in [*diff["first"], *diff["second"]])  # a changed file
    return FilePaneState(path=path, mode="diff" if changed else "text", note=None,  # its mode
                         file_kind=file_kind(path))                          # and its kind


def folded_file(hub: ViewHub) -> FilePaneState | None:
    """The facts `pane_for` gives for the file the last fold put away (`View.remembered.file`; a selection of another
    row drops it, so it is the selected session's), for the edge peek's right edge. None while a file is
    open (it is shown) and when the fold put no file away. A read: nothing is applied, kept or pushed."""
    view = hub.view                                                          # the shared view as it is
    if view.file is not None or view.remembered is None or view.remembered.file is None:  # shown, or none put away
        return None                                                          # nothing to peek
    return pane_for(hub, view.remembered.file)                               # its mode by the one rule


def open_in_pane(hub: ViewHub, path: str) -> View:
    """Show `path` in the file pane: the shared view's file (shown even while folded) and its panel, pushed."""
    view = hub.apply(lambda v: open_file(v, path))                           # the view: saved, pushed
    hub.put("panels.file", pane_for(hub, path))                              # its mode
    return view                                                              # for the caller's answer
