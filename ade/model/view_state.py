"""The view as the page receives it: `model.view.View` as JSON. Pure. Apart from `model/state`, which would pass
its budget with them: the view's shapes
and their one function are a job of their own.
"""
from __future__ import annotations

from typing import TypedDict                                                 # JSON shapes

from ade.model.paths import folder_name                                      # a folder's name, as a row writes it
from ade.model.view import View, unfolded_paths                              # the shared view; its Diff tab's folds


class WidthsState(TypedDict):
    """The two kept widths, px; each is null until the person drags it (the page's rule applies)."""
    bar: int | None
    file: int | None
    shell: int | None                                                        # the shell's drawer, px


class ShownState(TypedDict):
    """What the last fold hid."""
    wings: list[str]
    file: str | None
    centre: bool                                                             # False: the file was alone


class AgentsState(TypedDict):
    """The agent view's place, as its row in the list draws it and its press sends it."""
    folder: str                                                              # absolute, as the view opened in it
    where: str                                                               # the folder as a session row writes it
    model: str | None                                                        # null: no flag
    effort: str | None                                                       # null: no flag


class ViewState(TypedDict):
    """`model.view.View`, as JSON."""
    selected: str | None
    tab: str
    file: str | None
    wings: list[str]                                                         # sorted
    remembered: ShownState | None
    collapsed: list[str]                                                     # sorted
    subagent: str | None
    branch_shown: bool
    widths: WidthsState
    centre: bool                                                             # False: the file alone
    unfolded: list[str]                                                      # the selected row's unfolded files
    filter: str | None                                                       # the filter's text; null: closed
    shell: bool                                                              # the shell's drawer shown
    last: str | None                                                         # the row last selected (the start card's)
    agents: AgentsState | None                                               # the agent view's row; null: none
    only_folder: str | None                                                  # the filter's folder (`~/…`); null: all


def view_state(view: View) -> ViewState:
    """The view as JSON: enums by value, sets as sorted lists; the agent view's place with its folder's words."""
    remembered = None if view.remembered is None else ShownState(            # what the last fold hid
        wings=sorted(w.value for w in view.remembered.wings), file=view.remembered.file,
        centre=view.remembered.centre)                                       # the file alone, or beside the session
    return ViewState(selected=view.selected, tab=view.tab.value, file=view.file,  # what is selected and open
                     wings=sorted(w.value for w in view.wings), remembered=remembered,  # the wings, the memory
                     collapsed=sorted(s.value for s in view.collapsed), subagent=view.subagent,  # sections, strip
                     branch_shown=view.branch_shown, widths=WidthsState(bar=view.widths.bar, file=view.widths.file, shell=view.widths.shell),
                     centre=view.centre, unfolded=unfolded_paths(view), filter=view.filter, shell=view.shell,  # C; SH
                     last=view.last, agents=_agents(view),                   # kept while nothing is selected; the row
                     only_folder=view.only_folder)                           # the filter's folder


def _agents(view: View) -> AgentsState | None:
    """The agent view's place as its row draws it (`where`: `model.paths.folder_name`, a session row's rule), or
    None."""
    place = view.agents                                                      # set by the view's opening
    if place is None:                                                        # no row
        return None                                                          # null
    return AgentsState(folder=place.folder, where=folder_name(place.folder), model=place.model, effort=place.effort)
