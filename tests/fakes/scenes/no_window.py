"""The scene `no_window` (`--scene no_window`): the backend is served without a window, as `ade
--no-window` serves it (`Adapters.window` False): no `ADDRESS` line until something asks it for a window. Nothing
else changes."""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder


def prepare(adapters, root: Path) -> None:
    """`adapters.window` set to False before the backend is built."""
    adapters.window = False                                                  # read by `launcher.serve`
