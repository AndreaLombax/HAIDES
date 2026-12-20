"""The scene `diff_many` (`--scene diff_many`): the scene `diff` (the look's rows; «write the api guide»
in `~/guide`, seven files of its own and two others), and five more files its session wrote in the guide, untracked:
twelve in the first group, where the Diff tab's filter line appears, and one of them 450 lines long, where an unfolded
file shows 200 lines, then `… 250 more lines`. `add` puts more such files in (a check that wants eleven or more
files, or a new panel). Why a scene: no other scene has a file longer than 200 lines or twelve files in one group.
Every name and line is made up.
"""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder

from ade.adapters.git_reader import GitResult                                # what git prints
from tests.fakes.scenes import diff                                          # the guide's checkout
from tests.usecases.changes_rig import STATUS, edit, jsonl, status, untracked  # git's lines, a transcript's

LONG = "guide/long.py"                                                       # the long file, 450 lines
MORE = {LONG: 450, "guide/menu.py": 30, "guide/pages.py": 20, "tests/test_menu.py": 12,
        "tests/test_pages.py": 8}                                            # path → lines, as the guide grows


def _text(path: str, count: int) -> str:
    """`count` made-up lines of Python, named after the file, so that no two files read alike."""
    name = Path(path).stem                                                   # `long`, `menu`…
    return "".join(f"{name}_{n} = scan(page, {n})\n" for n in range(count))  # one assignment a line


def add(adapters, files: "dict[str, int]") -> None:
    """Files the guide's session wrote, untracked: on the fake disk, in git's status of the checkout and of each file,
    and in the session's transcript (appended), so that the next read of the Diff tab lists them first."""
    ok = lambda out: GitResult(0, out, "", False)                            # a clean answer
    for path, count in files.items():                                        # each file
        adapters.fs.add_file(f"{diff.GUIDE}/{path}", _text(path, count))     # its text
        adapters.git.answers[(*STATUS, "--", f":(literal){path}")] = ok(status(untracked(path.encode()),
                                                                                branch=diff.BRANCH))
    whole = adapters.git.answers[STATUS].stdout                              # the checkout's status as it stands
    adapters.git.answers[STATUS] = ok(whole + b"".join(untracked(p.encode()) + b"\0" for p in files))  # then these
    transcript = next(p for p in adapters.transcripts.files if p.parent.name == "-home-user-guide")  # the session's
    adapters.transcripts.append(transcript, jsonl(*(edit(f"{diff.GUIDE}/{p}", diff.GUIDE) for p in files)))


def prepare(adapters, root: Path) -> None:
    """The scene `diff`, then the five more files."""
    diff.prepare(adapters, root)                                             # the guide's checkout
    add(adapters, MORE)                                                      # twelve in the first group
