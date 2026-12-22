"""The second host's file manager: the item selected in its Finder window (`open -R <path>`), else its folder alone
(`open <folder>`). The first is waited for at most the first host's bound, as its desktop's call is; the second is
started apart and never waited for (`adapters/spawn`). Both are argument lists with an absolute path, never a shell
line. The program is named by its full path. `exists` is the first host's: one `lstat`.
"""
from __future__ import annotations

from pathlib import Path                                                     # what is shown

from ade.adapters.file_manager import FileManager, FileManagerError          # the first host's; its error
from ade.adapters.macos.browser import OPENER                                # the system's opener
from ade.adapters.spawn import spawn                                         # the folder alone, started apart


class MacFileManager(FileManager):
    """`FileManager`, over the system's `open`: shows paths in the Finder; never opens a file itself."""

    def reveal(self, path: Path) -> str:
        """Show the absolute `path` selected in its folder (`"item"`), else open its folder alone (`"folder"`).
        Raises `ValueError` for a relative path and `FileManagerError` when nothing could be started."""
        if not path.is_absolute():                                           # as the first host's address would
            raise ValueError(f"relative path can't be shown: {path}")        # nothing starts
        if self._asked([OPENER, "-R", str(path)]):                           # the Finder selected it
            return "item"                                                    # done
        try:
            spawn([OPENER, str(path.parent)])                                # the folder, never the file
        except OSError as error:                                             # `open` not runnable
            raise FileManagerError(f"no file manager could be started: {OPENER}: {error.strerror}") from error
        return "folder"                                                      # its folder, nothing selected
