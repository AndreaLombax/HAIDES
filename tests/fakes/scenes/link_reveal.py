"""The scene `link_reveal` (`--scene mouse --scene link_reveal`): a file the session's checkout holds and a file
outside it that exists, for the clicks that show a path in its folder.

- `INSIDE` is on the fake disk under the folder of the default fixture's row `00000002` (`/home/user/project-1`,
  outside any repository, so the folder is its checkout): it is underlined as a `file`.
- `OUTSIDE` exists only for the fake file manager (`there`): nothing outside the checkout is put on the fake disk,
  as the app never reads it. It is underlined as `outside`. `GONE` lies beside it and is not there: no underline.

The fake file manager prints `REVEALED <absolute path>` for each path it would show (`tests/fakes/app.py`).

    .venv/bin/python -m tests.fakes.app --scene mouse --scene link_reveal
"""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder

FOLDER = "/home/user/project-1"                                              # the row's folder: its checkout
INSIDE = "made-up/in.md"                                                     # as the screen shows it, relative
OUTSIDE = "/home/user/made-up-out.md"                                        # outside, and there
GONE = "/home/user/made-up-gone.md"                                          # outside, and not there


def prepare(adapters, root: Path) -> None:
    """One file inside the checkout on the fake disk; one outside path named to the fake file manager."""
    adapters.fs.add_file(f"{FOLDER}/{INSIDE}", "made-up notes\n")            # inside: the pane can show it
    adapters.file_manager.there.add(OUTSIDE)                                 # outside: one `lstat` would find it
