"""The scene `unwritable_runtime` (`--scene unwritable_runtime`): the control file's
folder cannot be made (a made-up folder under `/proc`, where nothing can be created), so that a test sees the
backend serve on without outside control and say so in the launcher's line. Nothing is created anywhere."""
from __future__ import annotations

from dataclasses import replace                                              # the folders, one changed
from pathlib import Path                                                     # the app's folder

from ade.adapters.control_file import ControlFile                            # the real adapter, over another folder

UNWRITABLE = Path("/proc/ade-made-up/ade")                                   # no folder can be made under /proc


class _Runtime:
    """The fake environment with its runtime folder moved where nothing can be written."""

    def __init__(self, env):
        """The environment it stands in for."""
        self._env = env                                                      # every other folder as it was

    def app_dirs(self):
        """The same folders, the runtime one unwritable."""
        return replace(self._env.app_dirs(), runtime=UNWRITABLE)             # the control file's only


def prepare(adapters, root: Path) -> None:
    """The control file's adapter over an unwritable runtime folder; nothing else changes."""
    adapters.control = ControlFile(_Runtime(adapters.env))                   # its `write` raises an `OSError`
