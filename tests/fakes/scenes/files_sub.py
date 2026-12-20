"""The scene `files_sub` (`--scene files_sub`, after `--scene files`): row 00000003 is
started in `billing`, a folder below the scene's checkout, so that its Files tree is that folder's and a
click opens the file by its path in the checkout. Its git says where the folder lies (`--show-prefix`)."""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder

from ade.adapters.git_reader import GitResult                                # what git prints
from tests.fakes.scenes.files import CHECKOUT                                # the scene `files`' checkout
from tests.usecases.changes_rig import REV_PARSE, located                    # C's line; what git prints for it

BELOW = f"{CHECKOUT}/billing"                                                # where row 00000003 runs


def prepare(adapters, root: Path) -> None:
    """Row 00000003 moved into `billing`; `rev-parse` there names the checkout and the folder's place."""
    for entry in adapters.cli.entries:                                       # the fixture's three rows
        if entry.get("id") == "00000003":                                    # the third
            entry["cwd"] = BELOW                                             # started below the top
    scripted = adapters.git.run                                              # the scene `files`' git

    async def run(cwd: str, subcommand: str, *args: str) -> GitResult:
        """The checkout and `billing/` as the folder's place when asked there; the scene's answer otherwise."""
        result = await scripted(cwd, subcommand, *args)                      # refused or recorded as the fake does
        if (subcommand, *args) == REV_PARSE and cwd == BELOW:                # where the folder lies
            return GitResult(0, located(CHECKOUT, "billing/"), "", False)    # as git prints it there
        return result                                                        # as the scene answers
    adapters.git.run = run                                                   # the use case calls it by attribute
