"""The filter's results: a state part of their own, `search`, put at
every read of the list (`Sessions.on_selected`: after every poll) and at every `filter` and `filter-folder`, from the
view's text and folder, the rows the person sees (`Sessions.shown_rows`, the hidden ones already out) and the record's
hidden entries. The rules are `model/search`'s; the text is `model.view.View.filter` (closed: None; open with nothing
typed: ""), the folder `View.only_folder` (as the person reads it: `Sessions.shown`). Nothing is read from disk here: a
hidden entry's first prompt is the history's, read when the panel opens. The folder is let go, the line staying open,
when the selection moves to a row of another folder (`Sessions.on_moved`, never at a poll) and when a whole read of
the list leaves no row there (a failed read keeps it).
"""
from __future__ import annotations

from ade.adapters.clock import Clock                                         # «2h ago»
from ade.model.history_state import (FolderChosen, FolderOffer, SearchState, empty_search,  # the part's shapes
                                     hidden_state)
from ade.model.record import HISTORY_SHOWN                                   # the history's bound
from ade.model.search import (Folder, count_words, entries_in_folder, folder_label, folder_offer,  # the rules
                              folder_rest, in_folder, matching_entries, matching_rows, words)
from ade.model.session import Row                                            # a row
from ade.model.view import View, set_filter, set_only_folder                 # the view's text and folder
from ade.usecases.sessions import Sessions                                   # the rows, the record
from ade.usecases.view import ViewHub                                        # the view; the part


class Search:
    """No state of its own but the key the selection last moved to: the view holds the text and the folder,
    `Sessions` the rows and the record."""

    def __init__(self, hub: ViewHub, sessions: Sessions, clock: Clock):
        """The view and its part, the rows and the record, the wall clock."""
        self._hub, self._sessions, self._clock = hub, sessions, clock        # collaborators
        self._told: str | None = None                                        # the key the selection last moved to

    def apply(self, text: str | None) -> View:
        """`filter [text]`: the view's text set (`model.view.set_filter`: saved and pushed as every view change; None
        lets the folder go too), then the results put."""
        view = self._hub.apply(lambda v: set_filter(v, text))                # the line opened, typed in or closed
        self.refresh()                                                       # its results
        return view                                                          # as applied

    def choose_folder(self, path: str | None) -> View:
        """`filter-folder [folder]`: one folder's rows alone (the line opened if closed), or every folder again (None);
        a folder no row the person sees runs in is refused in words, nothing changed."""
        folder = None if path is None else self._sessions.shown(path)        # as the person reads it
        if folder is not None and not in_folder(self._sessions.shown_rows(), folder, self._sessions.shown):
            raise ValueError(f"filter-folder: no session in the list runs in {folder}")  # nothing to show
        view = self._hub.apply(lambda v: set_only_folder(v, folder))         # saved and pushed
        self.refresh()                                                       # its results
        return view                                                          # as applied

    def moved(self, row: Row | None) -> None:
        """`Sessions.on_moved`'s listener: the selection moved to ANOTHER row of another folder lets the folder go."""
        key = None if row is None else row.key                               # where it went
        told, self._told = self._told, key                                   # kept for the next move
        folder = self._hub.view.only_folder                                  # the folder chosen, if any
        if folder is None or row is None or key == told or self._sessions.shown(row.cwd) == folder:
            return                                                           # kept
        self._hub.apply(lambda v: set_only_folder(v, None))                  # every folder again, the line open
        self.refresh()                                                       # its results

    async def on_poll(self, row: Row | None) -> None:
        """After every read of the list (`Sessions.on_selected`'s listener): the results follow the new rows; a whole
        read that leaves no row in the chosen folder lets it go."""
        folder = self._hub.view.only_folder                                  # the folder chosen, if any
        if folder is not None and self._sessions.problem() is None and not in_folder(  # a whole read, none left
                self._sessions.shown_rows(), folder, self._sessions.shown):
            self._hub.apply(lambda v: set_only_folder(v, None))              # every folder again, the line open
        self.refresh()                                                       # whatever is selected

    def refresh(self) -> None:
        """Put `search`: nothing while the line is closed; else the drawn rows that match (in the folder, when one
        is chosen), then the hidden entries that match (the history's bound), the head's `n of m`, the folders
        offered (nothing typed, no folder chosen), those beyond the six, and the folder chosen."""
        view = self._hub.view                                                # the text and the folder
        if view.filter is None:                                              # closed: nothing of it
            self._hub.put("search", empty_search())                          # pushed only when it changed
            return                                                           # done
        rows, shown, folder = self._sessions.shown_rows(), self._sessions.shown, view.only_folder  # what is seen
        drawn = drawn_rows(self._sessions, view)                             # the rows drawn
        record = self._sessions.record                                       # the app's own record
        entries = () if record is None else record.hidden()                  # every hidden entry
        entries = entries if folder is None else entries_in_folder(entries, folder, shown)  # of the folder only
        hidden = matching_entries(entries, view.filter)[:HISTORY_SHOWN]      # the history's
        offering = folder is None and not words(view.filter)                 # nothing typed, no folder chosen
        offer, more = folder_offer(rows, shown) if offering else ((), 0)     # the six, the number beyond
        rest = folder_rest(rows, shown) if offering else ()                  # those beyond, drawn unfolded
        chosen = None if folder is None else FolderChosen(                   # as the line draws it
            path=next((r.cwd for r in in_folder(rows, folder, shown)), folder), label=folder_label(rows, folder, shown))
        now = self._clock.now()                                              # «2h ago»
        self._hub.put("search", SearchState(text=view.filter, keys=[r.key for r in drawn],
                                            hidden=[hidden_state(e, now) for e in hidden],
                                            count=count_words(len(drawn), len(rows)),  # `n of m`
                                            folders=[offered(f) for f in offer], folders_more=more, folder=chosen,
                                            folders_rest=[offered(f) for f in rest]))  # pushed


def offered(folder: Folder) -> FolderOffer:
    """A folder of the offer, as pushed: its path, its label, its rows."""
    return FolderOffer(path=folder.path, label=folder.label, sessions=folder.sessions)  # the pushed shape


def drawn_rows(sessions: Sessions, view: View) -> tuple[Row, ...]:
    """The rows `w`, `hide-all` and the keys over the list go over: every row the person sees, or those the open
    filter keeps (its folder's, then its words')."""
    rows = sessions.shown_rows()                                             # none hidden
    if view.only_folder is not None:                                         # one folder chosen
        rows = in_folder(rows, view.only_folder, sessions.shown)             # its rows alone
    return rows if view.filter is None else matching_rows(rows, view.filter)  # the line's, while open
