"""The system's folder dialog, made up: no helper runs and no window opens. A test or a scene says
whether there is one and what each opening does; every opening is recorded with the folder it was asked to open at.
One at a time, as the adapter: a second opening meanwhile is refused in the adapter's words."""
from __future__ import annotations

import asyncio                                                               # an opening held open for a while

from ade.adapters.folder_dialog import ALREADY_OPEN, FolderDialog, FolderDialogError  # the adapter it stands for


class FakeFolderDialog:
    """`present` is what `available` answers (none by default); `outcomes` what each `choose` does in turn, as
    (seconds it stays open, the folder chosen or None for a cancel, the refusal's words or None), the last one kept for
    every later call; `asked` records each `choose`'s start, `checks` counts `available`, `closes` counts `close`."""
    ADAPTER = FolderDialog                                                   # checked against it

    def __init__(self):
        """No dialog here; an opening answers a cancel at once."""
        self.present = False                                                 # what `available` answers
        self.outcomes: list[tuple[float, str | None, str | None]] = [(0.0, None, None)]  # in turn
        self.asked: list[str] = []                                           # each opening's folder
        self.checks, self.closes = 0, 0                                      # `available`, `close`
        self._open: asyncio.Event | None = None                              # set by `close` while one is open

    async def available(self) -> bool:
        """`present`, counted."""
        self.checks += 1                                                     # the start's one check
        return self.present                                                  # as scripted

    async def choose(self, start: str) -> str | None:
        """The next outcome: held open for its seconds (or until `close`), then its folder, its refusal or None."""
        if self._open is not None:                                           # one at a time
            raise FolderDialogError(ALREADY_OPEN)                            # the adapter's words
        self.asked.append(start)                                             # recorded
        held, path, error = self.outcomes.pop(0) if len(self.outcomes) > 1 else self.outcomes[0]  # the next
        closing = self._open = asyncio.Event()                               # open from now on
        try:
            if held:                                                         # a while, as a person takes
                try:
                    await asyncio.wait_for(closing.wait(), held)             # or until closed
                except TimeoutError:                                         # the usual end
                    pass                                                     # answered below
            if closing.is_set():                                             # ended by `close`
                return None                                                  # nothing chosen
            if error is not None:                                            # a refusal
                raise FolderDialogError(error)                               # in the words given
            return path                                                      # chosen, or None
        finally:
            self._open = None                                                # another may open

    async def close(self) -> None:
        """End an opening still held, counted."""
        self.closes += 1                                                     # the backend's stop
        if self._open is not None:                                           # one is open
            self._open.set()                                                 # it answers None
