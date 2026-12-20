"""A parent that is a list: the `ADDRESS` lines are kept, the parent's two moves (`address`, the end
of its input) are played by the test. Nothing is written to standard output and nothing is read from standard input."""
from __future__ import annotations

from typing import Callable                                                  # the two callbacks

from ade.adapters.parent_link import PREFIX, ParentLink                      # the adapter it stands for; its line


class FakeParentLink:
    """`lines` holds every line said, in order (`ADDRESS <url>`); `ask()` plays an `address` line, `end()` the end of
    the parent's input; `closes` counts `close`."""
    ADAPTER = ParentLink                                                     # checked against it

    def __init__(self):
        """Not listening yet."""
        self.lines: list[str] = []                                           # what the parent would have read
        self.closes = 0                                                      # `close` calls
        self._on_end: Callable[[], None] | None = None                       # told at the end of the input
        self._on_address: Callable[[], None] | None = None                   # told at an `address` line

    def say_address(self, url: str) -> None:
        """Keep the line, as the real one writes it."""
        self.lines.append(f"{PREFIX}{url}")                                  # kept

    async def listen(self, on_end: Callable[[], None], on_address: Callable[[], None]) -> None:
        """Keep the two callbacks for `end` and `ask`."""
        self._on_end, self._on_address = on_end, on_address                  # played by the test

    def close(self) -> None:
        """Counted."""
        self.closes += 1                                                     # one more

    def ask(self) -> None:
        """The parent writes `address`: answered once a first line was said, as the real one does."""
        if self._on_address is not None and self.lines:                      # listening, and a first line said
            self._on_address()                                               # a fresh address

    def end(self) -> None:
        """The parent closes its end of the input."""
        if self._on_end is not None:                                         # listening
            self._on_end()                                                   # the clean stop
