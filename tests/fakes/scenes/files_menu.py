"""The scene `files_menu` (`--scene files --scene files_sub --scene files_menu`): what the Files rows' menu acts on,
over the scene `files`' checkout (a file, a folder, a link leading out, `leak`, a deleted file,
`billing/config/legacy.py`) and row 00000003 started in `billing` (`files_sub`).

- `SPACED` is a file at the top whose name holds spaces; `INNER` a link inside the checkout to `README.md` (a link row
  that is not `outside`: the file's menu).
- Every path on the fake disk (files, folders, links) is named to the fake file manager's `there`: its `exists` is the
  real adapter's one `lstat`, and here the disk is the scene's. The deleted file is on no disk: not there.

The fake file manager prints `REVEALED <absolute path>`, the fake default program `OPENED <absolute path>`
(`tests/fakes/app.py`).

    .venv/bin/python -m tests.fakes.app --scene files --scene files_sub --scene files_menu
"""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder

from tests.fakes.scenes.files import CHECKOUT                                # the scene `files`' checkout

SPACED = "notes with space.md"                                               # a name with spaces, at the top
INNER = "readme-link.md"                                                     # a link inside, to a file inside


def prepare(adapters, root: Path) -> None:
    """Two more entries on the scene's disk; every path of that disk named to the fake file manager."""
    fs = adapters.fs                                                         # the scene `files`' checkout
    fs.add_file(SPACED, "made-up notes\n")                                   # a name with spaces
    fs.add_link(INNER, f"{CHECKOUT}/README.md")                              # inside, to a file inside
    adapters.file_manager.there.update({*fs.files, *fs.dirs, *fs.links})     # one `lstat` would find each
