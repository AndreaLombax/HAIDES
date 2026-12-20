"""The scene `centres_left` (`--scene files --scene shell --scene centres_left`): a layout left by a run that quit on
row `00000002` on its Diff tab with a changed file of the scene `files` open, the bar and the key menu shown and the
bar dragged, and «Open on» kept as «the session alone»: the start opens the session alone with the frame kept, and
«Resume where I left» brings back the wings and the session's centre. Given after `files`, whose checkout and git it
reads; made-up values only.
"""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder

ROW = "00000002"                                                             # the row left selected
FILE = "billing/config/loader.py"                                            # a changed file of the scene `files`


def prepare(adapters, root: Path) -> None:
    """The kept layout and «Open on» the session alone."""
    adapters.store.settings = {**adapters.store.settings, "start": "session_alone"}  # read by the start
    adapters.store.layout = {"selected": ROW, "last": ROW, "tab": "diff", "file": FILE,  # the centre left
                             "wings": ["bar", "menu"], "widths": {"bar": 300}}  # the frame left
