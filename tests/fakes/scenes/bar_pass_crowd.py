"""The scene `bar_pass_crowd` (`--scene bar_pass --scene bar_pass_crowd`): twelve background rows more in the list,
listed after the default fixture's three, none running, so that the Sessions list is long too. Every name, id and
path is made up.
"""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder

from tests.fakes.scenes import files                                         # the rows' folder

ROWS = 12                                                                    # rows added to the list
T = 1794500000000                                                            # older than the fixture's rows, in ms


def _entry(n: int) -> dict:
    """A listed background row with no process, in the recorded shape."""
    return {"id": f"{0xb0 + n:08x}", "cwd": files.CHECKOUT, "kind": "background", "startedAt": T + n,
            "sessionId": f"00000000-0000-4000-8000-{0xb0 + n:012x}", "name": f"made-up crowd row {n}",
            "status": "idle", "state": "done"}                               # not running


def prepare(adapters, root: Path) -> None:
    """The rows added after the ones the list holds."""
    adapters.cli.entries = [*adapters.cli.entries, *(_entry(n) for n in range(1, ROWS + 1))]  # listed from the start
