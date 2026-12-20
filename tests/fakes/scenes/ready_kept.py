"""The scene `ready_kept` (`--scene ready_mark --scene ready_kept`): `ready.json` as a last run left it, over the scene
`ready_mark`'s list. The fake app's stores live in its process, so the browser cannot start twice on one folder: this
scene seeds what the last start wrote, as `centres_left` seeds the layout a last run left.

- `HERE` was ready when the app was closed and still reads «your turn»: still ready.
- `IDLE` read «working» at the last run's last whole read and reads «your turn» now: finished while the app was closed.
- `WORKS` was ready and works again; `NEEDS` worked and asks now: neither is ready.

Given after `ready_mark`, whose rows it names; made-up keys only.
"""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder

from tests.fakes.scenes.ready_mark import HERE, IDLE, NEEDS, WORKS           # the rows it names


def prepare(adapters, root: Path) -> None:
    """The two kept lists, as the last run wrote them."""
    adapters.ready.ready = [HERE, WORKS]                                     # ready at the close
    adapters.ready.working = [IDLE, NEEDS]                                   # working at the last whole read
