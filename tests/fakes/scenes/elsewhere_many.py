"""The scene `elsewhere_many` (`--scene elsewhere_many`): the scene `elsewhere` and four more
sessions started outside the app in `~/books` (seven in all: five in sight, `… 2 more`). Every name and id is made up.
"""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder

from tests.fakes.scenes import elsewhere                                     # the three of the picture

MORE = [f"000000f{n}" for n in range(1, 5)]                                  # four more strangers' keys


def prepare(adapters, root: Path) -> None:
    """The scene `elsewhere`, then four background sessions outside the app."""
    elsewhere.prepare(adapters, root)                                        # the picture's three
    adapters.cli.entries = [*adapters.cli.entries, *({"id": key, "cwd": f"{elsewhere.HOME}/books", "kind": "background",
                                                      "startedAt": 1794508500000 + n, "state": "done",
                                                      "sessionId": f"00000000-0000-4000-8000-{0xf0 + n:012x}",
                                                      "name": f"made-up nightly {n}"} for n, key in enumerate(MORE, 1))]
    adapters.claim.strangers |= set(MORE)                                    # not the app's own either
