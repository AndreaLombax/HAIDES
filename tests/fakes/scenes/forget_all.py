"""The scene `forget_all` (`--scene hidden --scene forget_all`): Claude Code accepts a delete. The fake's own
`claude rm` leaves the entry listed, which the app reads as a refusal; here `claude rm <id>` also takes the entry out of
the list, as Claude Code does once it deleted a session, so that the history's «forget all» empties the history of the
scene `hidden` (whose held session is still listed). Given after `hidden`; nothing else changes.
"""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder


def prepare(adapters, root: Path) -> None:
    """The fake CLI's delete, wrapped: the entry leaves the list, then the fake's own answer."""
    cli = adapters.cli                                                       # the scene `hidden`'s list
    remove = cli.remove                                                      # the fake's own delete

    async def accepted(session: str, cwd: str):
        """`claude rm <id>` accepted: no longer listed, then answered as the fake answers."""
        cli.entries = [e for e in cli.entries if e.get("id") != session]     # deleted: gone from the list
        return await remove(session, cwd)                                    # recorded, code 0
    cli.remove = accepted                                                    # from the first delete on
