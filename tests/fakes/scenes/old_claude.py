"""The scene `old_claude` (the first-run words): an old Claude Code that still lists its sessions. The bar says
the verdict beside the rows the list gave, and the pane's card says it while nothing is selected. Every value here is
made up."""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder


def prepare(adapters, root: Path) -> None:
    """`claude --version` prints a version below the floor; the list reads whole."""
    adapters.cli.outcomes["version"] = "2.1.300 (Claude Code)"               # older than 2.1.317
