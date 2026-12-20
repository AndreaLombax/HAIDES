"""Two acts on a path of the tree Files shows, for the selected session: shown selected in its folder by the file
manager (`reveal-file`), or opened with the desktop's default program (`open-default`).

The path is the one a Files row carries, relative to the session's checkout (`checkout_path`), never a string of the
screen: a name with a space, a colon or a quote is a name. Before anything is read it is taken exactly as `open-file`
takes it: one spelling (`normpath`), never absolute, never climbing out (`ValueError`). Then the same confinement as
every read (`Changes.confine`, links followed, `OutsideRoot` when it leaves the checkout), with the refusals worded as
`usecases.links` words its own.

`reveal-file` confines the PARENT folder only and shows the item as written there, after one `lstat`
(`FileManager.exists`): a link is shown as itself, never followed to its target, whether it leads inside, outside or
nowhere. `open-default` confines the WHOLE path, so a link that leads out is refused, checks that it is there
(`Changes.on_disk`), and hands the adapter the resolved absolute path, never the typed one; the adapter then opens only
a plain file with no execute bit (`adapters/default_app`). Nothing here writes, moves, renames or deletes.
"""
from __future__ import annotations

import asyncio                                                               # the adapters' calls run in a thread
import posixpath                                                             # a path of the checkout, lexically
from pathlib import Path                                                     # what the adapters are given
from typing import TypedDict                                                 # the answer's shape

from ade.adapters.default_app import DefaultApp, DefaultAppError             # the one way a file is opened
from ade.adapters.file_manager import FileManager, FileManagerError          # the one way an item is shown
from ade.model.paths import OutsideRoot                                      # a path that leaves the checkout
from ade.model.session import Row                                            # a session
from ade.model.state import Problem                                          # what the page receives
from ade.usecases.changes import Changes                                     # confinement to the checkout
from ade.usecases.links import RevealAnswer                                  # `reveal-link`'s answer, the same shape
from ade.usecases.sessions import Sessions                                   # the rows of the last poll
from ade.usecases.view import ViewHub                                        # the selection

NO_APP = "no default program can be started here"                            # a backend built without the adapter


class OpenAnswer(TypedDict):
    """The answer of `open-default`: `default-program` when the opener was started, None when it was not; the
    checkout-relative path asked for; the problem when there was one (said on the message line)."""
    opened: str | None
    target: str
    problem: Problem | None


def checkout_path(path: str, command: str) -> str:
    """`path` in one spelling, relative to the checkout and inside it lexically, as `open-file` reads its own; else
    a `ValueError` naming `command`. Nothing is read."""
    clean = posixpath.normpath(path)                                         # one spelling
    if posixpath.isabs(clean) or clean == ".." or clean.startswith("../"):   # outside the checkout
        raise ValueError(f"{command} takes a path inside the selected session's checkout, not {path!r}")
    return clean                                                             # relative, inside


class FileActs:
    """Shows in its folder, or opens with the default program, a path of the selected session's checkout."""

    def __init__(self, hub: ViewHub, sessions: Sessions, changes: Changes, file_manager: FileManager,
                 default_app: DefaultApp | None):
        """Nothing is shown until `reveal`, nothing opened until `open_default`; `default_app` None: none here."""
        self._hub, self._sessions, self._changes = hub, sessions, changes    # the selection, the confinement
        self._files, self._app = file_manager, default_app                   # the file manager; the opener

    async def reveal(self, path: str) -> RevealAnswer:
        """Show the item at `path` selected in its folder: its parent confined, the item as written there, on disk
        by one `lstat`. Refused with why (`ValueError`): a path out of the checkout lexically or through its parent,
        the checkout itself, an item not there; no session selected: `LookupError`."""
        clean = checkout_path(path, "reveal-file")                           # before any read
        if clean == ".":                                                     # the checkout itself
            raise ValueError(f"not shown: {path} is the checkout itself, not a file")
        row = self._row(path, "shown")                                       # the selected session
        parent, name = posixpath.split(clean)                                # the folder, the item's name
        folder = await self._confined(row, parent, path, "shown") if parent else ""  # the top's parent: the root
        full = posixpath.join(await self._changes.root(row), folder, name)   # absolute, the item as written
        if not await asyncio.to_thread(self._files.exists, Path(full)):      # one `lstat`
            raise ValueError(f"not shown: {path}: No such file or directory")
        try:
            shown = await asyncio.to_thread(self._files.reveal, Path(full))  # bounded, blocking: off the loop
        except FileManagerError as error:                                    # nothing could be started
            problem = Problem(kind="file-manager", message=f"not shown: {path}: {error}", raw=None)  # said
            return RevealAnswer(shown=None, target=clean, problem=problem)   # nothing was shown
        return RevealAnswer(shown=shown, target=clean, problem=None)         # `item` or `folder`

    async def open_default(self, path: str) -> OpenAnswer:
        """Open the file at `path` with the default program: the whole path confined (links followed), there, then
        handed resolved to the adapter, which opens only a plain file. Refused with why (`ValueError`): a path out of
        the checkout, the checkout itself, a path not there; no session selected: `LookupError`; no adapter here:
        `RuntimeError`. The adapter's own refusal or failure is the answer's problem."""
        clean = checkout_path(path, "open-default")                          # before any read
        row = self._row(path, "opened")                                      # the selected session
        if self._app is None:                                                # a backend built without it
            raise RuntimeError(f"not opened: {path}: {NO_APP}")              # said, nothing read
        relative = await self._confined(row, clean, path, "opened")          # every link followed
        if not relative:                                                     # the checkout itself
            raise ValueError(f"not opened: {path} is the checkout itself, not a file")
        if not await self._changes.on_disk(row, relative):                   # confined, but not there
            raise ValueError(f"not opened: {path}: No such file or directory")
        full = posixpath.join(await self._changes.root(row), relative)       # resolved, absolute
        try:
            await asyncio.to_thread(self._app.open, Path(full))              # one `stat`, then started apart
        except DefaultAppError as error:                                     # not a plain file, or no opener
            problem = Problem(kind="default-app", message=f"not opened: {path}: {error}", raw=None)  # said
            return OpenAnswer(opened=None, target=clean, problem=problem)    # nothing was opened
        return OpenAnswer(opened="default-program", target=clean, problem=None)  # started

    async def _confined(self, row: Row, relative: str, said: str, verb: str) -> str:
        """`relative` (to the checkout) after every link is followed, relative to the checkout; refused in words that
        name `said` and `verb` when it leaves the checkout or cannot be resolved."""
        try:
            return await self._changes.confine(row, relative)                # links followed
        except OutsideRoot as error:                                         # a link or a path that leaves it
            raise ValueError(f"not {verb}: {said} lies outside {self._where(row)}") from error
        except OSError as error:                                             # a loop of links, unreadable
            raise ValueError(f"not {verb}: {said}: {error.strerror or error}") from error

    def _where(self, row: Row) -> str:
        """The checkout as a refusal names it: the session's, or the worktree Files shows instead."""
        folder = self._changes.shown_folder(row)                             # the session's folder, or the worktree
        return f"the checkout of {row.name or row.key}" if folder == row.cwd else f"the worktree shown, {folder}"

    def _row(self, path: str, verb: str) -> Row:
        """The selected row as the last poll listed it; a `LookupError` in the words of `usecases.links` when none."""
        key = self._hub.view.selected                                        # the shared selection
        row = next((r for r in self._sessions.rows() if r.key == key), None)  # the follow rule: read now
        if row is None:                                                      # nothing selected
            raise LookupError(f"not {verb}: {path} names a file, and no session is selected")
        return row                                                           # the session whose tree it is
