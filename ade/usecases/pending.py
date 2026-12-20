"""The panels' first reads under way for the selected session, pushed as `panels.pending` (`model.pending`).

`Sessions` begins the names when a follow will root a session row and ends each one when its follower's `follow`
returns or raises. Every `begin` and every `clear` moves a count, the token: a name is ended only by the token of the
begin that is still current, so a follow overtaken by a newer selection, or by a newer re-root of the same row, ends
nothing of the newer one (a row's key would not tell A → B → A, or a worktree pick, apart).
"""
from __future__ import annotations

from ade.model.pending import NAMES, without                                 # the names; one taken out
from ade.usecases.view import ViewHub                                        # the pushed tree


class Pending:
    """One per backend, over the hub: what `panels.pending` holds, and the token that may end it."""

    def __init__(self, hub: ViewHub):
        """No name, no begin yet."""
        self._hub = hub                                                      # where `panels.pending` is put
        self._token = 0                                                      # moved by every `begin` and `clear`
        self._names: list[str] = []                                          # as pushed

    def begin(self) -> int:
        """Every name of `model.pending.NAMES` is pending from now on (pushed when that changes what is drawn);
        returns the token that ends them. A begin over a begin supersedes it: the older token ends nothing."""
        self._token += 1                                                     # the older token is stale from now on
        self._put(list(NAMES))                                               # all three wait
        return self._token                                                   # for `end` and `end_all`

    def end(self, name: str, token: int) -> None:
        """`name`'s read ended (returned or raised): it leaves `panels.pending`, unless `token` is stale."""
        if token == self._token:                                             # still the current begin's
            self._put(without(self._names, name))                            # the others stay

    def end_all(self, token: int | None) -> None:
        """Every name of the begin `token` leaves (a follow that runs no follower); nothing for a stale token or
        None."""
        if token is not None and token == self._token:                       # still the current begin's
            self._put([])                                                    # none waits

    def clear(self) -> None:
        """No name, and every token given so far is stale (the selection moved, or nothing is followed)."""
        self._token += 1                                                     # every earlier begin ends nothing
        self._put([])                                                        # none waits

    def _put(self, names: list[str]) -> None:
        """Keep and push `names` (the hub pushes nothing when they are the same as drawn)."""
        self._names = names                                                  # as pushed
        self._hub.put("panels.pending", names)                               # the page draws the signs
