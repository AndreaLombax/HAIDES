"""The scene `look` (`--look`, `--scene look`): the list is the eight made-up rows of `tests/fixtures/look-sessions.json`,
which `tests/e2e/test_look.py` reads."""
from __future__ import annotations

import json                                                                  # the fixture
from pathlib import Path                                                     # its place

LOOK = Path(__file__).resolve().parents[2] / "fixtures" / "look-sessions.json"  # eight made-up rows
# Its start times are arranged so that the order by the first start draws the rows by group.


def prepare(adapters, root: Path) -> None:
    """The fake CLI lists the look's rows, as Claude Code would list them; nothing else changes."""
    adapters.cli.entries = json.loads(LOOK.read_text(encoding="utf-8"))["data"]  # what the next read returns
