"""The system's folder dialog (in the person's words: «the folder
button should open the explorer to select it»). The dialog itself runs in a helper process for another interpreter
(`_folder_dialog_gtk.py`, run by the Python the app's environment was made from, which has the desktop's GTK 4); this
adapter runs it through `_process`, never on the backend's loop:

- `available()`: the helper's `--check`, once, bounded (`FOLDER_DIALOG_CHECK_S`), at the real app's start; a failure
  reads as «none» and is logged once (the new-session panel then draws no browse control). In the packaged app
  (`self_exec.is_packaged`) it is «none» with nothing run.
- `choose(start)`: the helper on `start`, one at a time, for at most `FOLDER_DIALOG_MAX_S`, ended by closing its
  input; the chosen folder's absolute path, None when cancelled, or `FolderDialogError` in the app's words.
- `close()`: ends a dialog still open (the backend's stop).

Its command line is a constructor argument: the default runs the GTK helper; every test gives a stand-in of its own.
"""
from __future__ import annotations

import asyncio                                                               # the bound on an open dialog
import os                                                                    # the path's bytes
import sys                                                                   # the base interpreter
from pathlib import Path                                                     # the helper's file
from typing import Sequence                                                  # a command line

from ade.adapters import self_exec                                           # no base interpreter when packaged
from ade.adapters._process import Failed, Streamed, run, stream              # one bounded run; the streamed one
from ade.adapters.log import Log                                             # what failed, once
from ade.model.settings import FOLDER_DIALOG_CHECK_S, FOLDER_DIALOG_MAX_S    # the two bounds

HELPER = Path(__file__).resolve().with_name("_folder_dialog_gtk.py")         # run by its path, as a file
CHOSEN, CANCELLED = 0, 1                                                     # the helper's exit codes (2: failed)
CHECK_MAX_BYTES = 4096                                                       # what `--check` may print
ALREADY_OPEN = "the folder dialog is already open"                           # a second press meanwhile
COULD_NOT_OPEN = "the folder dialog could not open"                          # the helper failed
CLOSED_AFTER = "the folder dialog was closed after five minutes"             # the bound (`FOLDER_DIALOG_MAX_S`)
_RAW_CHARS = 400                                                             # what a log line keeps of the helper's words


class FolderDialogError(RuntimeError):
    """The dialog could not be shown, or was ended: the message is the app's words; `raw` the helper's own, logged,
    never shown."""

    def __init__(self, message: str, raw: str = ""):
        """`message` as the page says it; `raw` what the helper wrote."""
        super().__init__(message)                                            # the app's words
        self.raw = raw                                                       # the helper's


def default_helper() -> tuple[str, ...]:
    """The GTK helper's command line: the base interpreter, isolated, the helper by its path."""
    return (getattr(sys, "_base_executable", sys.executable), "-I", str(HELPER))  # never the app's environment


class FolderDialog:
    """The system's folder dialog, through a helper process; one open at a time."""

    def __init__(self, log: Log, helper: Sequence[str] | None = None, max_s: float = FOLDER_DIALOG_MAX_S,
                 check_s: float = FOLDER_DIALOG_CHECK_S):
        """`helper` is the command line the folder (or `--check`) is added to; with None, the GTK helper. `max_s`
        and `check_s` are the two bounds (a test gives small ones)."""
        self._log, self._helper = log, tuple(default_helper() if helper is None else helper)  # who says; what runs
        self._max_s, self._check_s = max_s, check_s                          # the bounds
        self._open: Streamed | None = None                                   # the dialog open now, if any
        self._said_none, self._closing = False, False                        # «none» logged once; `close` asked

    async def available(self) -> bool:
        """Whether the dialog can be shown here: `--check`, bounded; a failure is «none», logged once. In the
        packaged app it is «none» with nothing run: its helper needs the base interpreter."""
        if self_exec.is_packaged():                                          # no interpreter to run the helper with
            return self._none("not in the packaged app")                     # none, said once
        try:
            ran = await run([*self._helper, "--check"], None, None, self._check_s, CHECK_MAX_BYTES)  # bounded
        except OSError as error:                                             # the interpreter or the file is missing
            return self._none(f"{type(error).__name__}: {error}")            # none
        if ran.code == CHOSEN:                                               # it imports, it can open
            return True                                                      # the browse control is drawn
        said = ran.stderr.decode("utf-8", "replace").strip()[-_RAW_CHARS:]   # its own words
        return self._none("no answer within the bound" if ran.code is None else f"exit code {ran.code}: {said}")

    def _none(self, reason: str) -> bool:
        """«none», logged the first time only."""
        if not self._said_none:                                              # once
            self._said_none = True                                           # said
            self._log.event("folder_dialog.none", reason=reason)             # the why, for whoever looks
        return False                                                         # no dialog

    async def choose(self, start: str) -> str | None:
        """The folder chosen in the dialog opened at `start` (absolute), None when cancelled. Raises
        `FolderDialogError`: another one is open, the helper failed or could not start, or the bound was reached
        (the helper is ended then). The helper is always ended and reaped before this returns."""
        if self._open is not None:                                           # one at a time
            raise FolderDialogError(ALREADY_OPEN)                            # said, the first one stays
        try:
            child = await stream([*self._helper, start], None, None)         # the dialog's process
        except OSError as error:                                             # it cannot start
            raise self._failed(f"{type(error).__name__}: {error}") from error
        self._open, self._closing = child, False                             # open from now on
        try:
            return await self._answer(child)                                 # the path, or None
        finally:                                                             # every way out, cancellation too
            await child.end()                                                # input, terminate, kill: reaped
            self._open = None                                                # another may open

    async def _answer(self, child: Streamed) -> str | None:
        """Read the helper's one line within the bound, then its end: the path, None (cancelled), or a refusal."""
        try:
            line = await asyncio.wait_for(child.line(), self._max_s)         # the folder, or the end of its output
        except TimeoutError:                                                 # still open at the bound
            self._log.event("folder_dialog.closed", reason=f"open over {self._max_s:g} s")
            raise FolderDialogError(CLOSED_AFTER) from None                  # `choose` ends it
        except Failed as error:                                              # a line past the stream's bound
            raise self._failed(str(error)) from error
        path = os.fsdecode(line) if line else ""                             # as the disk spells it
        if path.startswith("/"):                                             # an absolute path: chosen
            return path                                                      # the folder
        code = await child.end()                                             # its exit code, once it ended
        if line is None and (code == CANCELLED or self._closing):            # «cancelled», or ended by `close`
            return None                                                      # nothing chosen
        raise self._failed(f"exit code {code}: {child.said()[-_RAW_CHARS:]}")  # anything else

    def _failed(self, raw: str) -> FolderDialogError:
        """The refusal for a helper that failed, its words logged (never shown)."""
        self._log.event("folder_dialog.failed", error=raw)                   # for whoever looks
        return FolderDialogError(COULD_NOT_OPEN, raw)                        # the app's words

    async def close(self) -> None:
        """End a dialog still open (the backend stops); its `choose` then answers as the helper's end says."""
        if self._open is not None:                                           # one is open
            self._closing = True                                             # its end is not a failure
            await self._open.end()                                           # input, terminate, kill: reaped
