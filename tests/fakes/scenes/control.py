"""The scene `control` (`--scene control`): says on standard error where the backend will write its control file, so
that a test in another process can read it while the fake app serves and see it gone after the end. The path only:
never the token. Nothing else changes."""
from __future__ import annotations

import sys                                                                   # standard error
from pathlib import Path                                                     # the app's folder

from ade.adapters.control_file import FILE_NAME                             # the file's name

LINE = "CONTROL"                                                             # the line's first word


def prepare(adapters, root: Path) -> None:
    """Print `CONTROL <path>` on standard error: the runtime folder of the fake environment, under `root`."""
    path = adapters.env.app_dirs().runtime / FILE_NAME                       # where `ControlFile.write` puts it
    print(f"{LINE} {path}", file=sys.stderr, flush=True)                    # read by the test, before ADDRESS
