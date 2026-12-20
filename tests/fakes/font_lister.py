"""A font list a test sets: the families of a made-up machine, None for one without `fc-list`, or an error to
raise; sorted and made unique by the real lister's own rule."""
from __future__ import annotations

from ade.adapters.font_lister import FontLister, FontListError, _sorted_unique  # the adapter; its order


class FakeFontLister:
    """`families` is what `fc-list` would list (None: no `fc-list`); `error`, when set, is raised instead."""
    ADAPTER = FontLister                                                     # checked against it

    def __init__(self, families: list[str] | None = None):
        """With None, a machine like the reference one: two families, one listed twice."""
        self.families = ["Hack Nerd Font Mono", "Source Code Pro", "Hack Nerd Font Mono"] if families is None \
            else families                                                    # made up
        self.error: FontListError | None = None                              # a failing fc-list, when a test wants one

    async def monospace_families(self) -> list[str] | None:
        """The families each once, sorted as the real lister sorts them; None when there is no `fc-list`."""
        if self.error is not None:                                           # fc-list failed
            raise self.error                                                 # as the real one raises it
        return None if self.families is None else _sorted_unique(self.families)  # the real order
