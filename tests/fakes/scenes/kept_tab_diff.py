"""The scene `kept_tab_diff` (`--scene kept_tab_diff`, before `log_file`): the layout `log_file` keeps, with the Diff
tab shown instead of the Session tab, so that a start opens with no box for the session's widget."""
from __future__ import annotations

from pathlib import Path                                                     # the fake app's folder

from tests.fakes.scenes.log_file import seed                                 # the kept layout, its tab named


def prepare(adapters, root: Path) -> None:
    """Keep `log_file`'s layout with the Diff tab shown."""
    seed(adapters, tab="diff")                                               # the session's widget has no box
