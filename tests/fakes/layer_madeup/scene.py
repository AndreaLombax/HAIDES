"""The made-up layer's scene (`--layer tests.fakes.layer_madeup --scene tests.fakes.layer_madeup.scene`): answers for
the default fixture's three sessions: a mapping for the first (a mark, a `search` word, a nested value), a raise for
the second, nothing for the third. Nothing is read from disk."""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder

from tests.fakes import layer_madeup                                         # the made-up layer

FIRST, SECOND = "00000000-0000-4000-8000-000000000001", "00000000-0000-4000-8000-000000000002"  # the fixture's ids
ANSWER = {"mark": "made-up mark one", "search": "made-up-word", "nested": {"made-up": [1, 2.5, None]}}  # the first's


def prepare(adapters, root: Path) -> None:
    """The first session answers `ANSWER`, the second raises, the third has nothing."""
    layer_madeup.ANSWERS.clear()                                             # this run's answers only
    layer_madeup.ANSWERS.update({FIRST: ANSWER, SECOND: RuntimeError("made-up failure")})  # by session id
