"""The scene `diff_listed` (`--scene diff_listed`): the scene `diff` whose session also edited two files git shows no
change for, so that the Diff tab's `listed` holds them: `ignored.log` inside the guide's checkout (on the fake disk, in
no git record) and `/elsewhere/x.py` outside it. Every name is made up here.
"""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder

from tests.fakes.scenes import diff                                          # the guide's checkout, its git, its rows
from tests.usecases.changes_rig import edit, jsonl                           # the recorded edit call, a transcript

LISTED = ("ignored.log", "/elsewhere/x.py")                                  # touched, no change: inside, then outside


def prepare(adapters, root: Path) -> None:
    """The scene `diff`, then its session's transcript with the two edits more."""
    diff.prepare(adapters, root)                                             # the rows, the checkout, git, the edits
    adapters.fs.add_file(f"{diff.GUIDE}/ignored.log", "made-up\n")           # on disk, unknown to git
    paths = [f"{diff.GUIDE}/{p}" for p in diff.TOUCHED] + [f"{diff.GUIDE}/{LISTED[0]}", LISTED[1]]  # every edit
    adapters.transcripts.write(diff.SESSION, jsonl(*(edit(p, diff.GUIDE) for p in paths)), "-home-user-guide")
