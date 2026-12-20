"""A highlighter that colours nothing: every line one plain piece, split by the real highlighter's own rule (what a
line is), so line counts and the join-back promise are the real ones. Colours are presentation."""
from __future__ import annotations

from ade.adapters.highlighter import Highlighter, _plain                     # the adapter it stands for; its lines


class FakeHighlighter:
    """`calls` holds every path asked about, in order."""
    ADAPTER = Highlighter                                                    # checked against it

    def __init__(self):
        """Nothing asked yet."""
        self.calls: list[str] = []                                           # the paths

    def tokens(self, path: str, text: str) -> list[list[tuple[str, str]]]:
        """Every line as one plain piece, as the real one gives for an unknown file."""
        self.calls.append(path)                                              # recorded
        return _plain(text)                                                  # the real rule
