"""The scene `view_row_kept` (`--scene agents_row --scene view_row --scene view_row_kept`): the app starts with the
agent view's place the last run left (`layout.json`'s `"agents"`), its folder `GONE`, gone since: the row is drawn at
the start with nothing selected and the view not running, and a press on it is refused. Every name is made up.
"""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder

from tests.fakes.scenes.agents_row import GONE                               # a folder no pty opens in

KEPT = {"folder": GONE, "model": None, "effort": None}                       # as `layout.json` keeps it


def prepare(adapters, root: Path) -> None:
    """The layout the last run left: only the place."""
    adapters.store.layout = {"agents": dict(KEPT)}                           # read by the start (`usecases/view`)
