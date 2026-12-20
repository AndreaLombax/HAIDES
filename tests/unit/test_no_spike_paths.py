"""No file under `ade/`, `tests/`, `tools/` or `docs/` points at the spike's code, which is not in the tree: a path
into the spike's folder (its name, a slash, then a file or folder name) may be written only on a line that also says
the words of `MARK`. A mention of the spike as an event («spike row a», «the spike proved») is no path and stays;
the raw recordings' folder and the spike's own cache folder are other names and are not paths into it.
"""
import re                                                                    # the path's form
from pathlib import Path                                                     # files

REPO = Path(__file__).resolve().parents[2]                                   # the repository's root
TREES = ("ade", "tests", "tools", "docs")                                    # where a pointer would mislead
PATH = re.compile(r"(?<![\w.-])spike/(?=[\w.])")                             # the folder, a slash, then a name
MARK = "removed at stage 5"                                                  # the words that make it history
FOLDER = "spike"                                                             # the made-up lines below are built from it


def pointers(root: Path) -> "list[str]":
    """`<file>:<line>` for every line under the four trees that names a path into the spike's folder without the
    words that say it was removed; caches left out."""
    out = []                                                                 # what points at a removed file
    for tree in TREES:                                                       # each tree
        for file in sorted((root / tree).rglob("*")):                        # every file under it
            if not file.is_file() or "__pycache__" in file.parts:            # a folder, or a cache
                continue                                                     # the next one
            text = file.read_text(encoding="utf-8", errors="replace")        # binary files read as replaced text
            out += [f"{file.relative_to(root).as_posix()}:{n}" for n, line in enumerate(text.splitlines(), 1)
                    if PATH.search(line) and MARK not in line]               # a pointer, not history
    return out                                                               # empty when nothing points at it


def test_no_file_points_at_the_spike_s_removed_code():
    # Catches: a comment, a docstring or a document that still sends the reader to a file that is gone.
    assert pointers(REPO) == []                                              # every such line names its removal


def test_the_rule_bites_and_lets_history_events_and_other_folders_pass(tmp_path):
    # Catches: a rule that never fires, or one that fires on a history line that names its removal, on the
    # spike named as an event, or on the raw recordings' and the cache's folders.
    (tmp_path / "docs").mkdir()                                              # a made-up tree
    (tmp_path / "docs" / "a.md").write_text(
        f"promoted from `{FOLDER}/run.py`\n"                                 # line 1: a pointer
        f"The code was in `{FOLDER}/` (`{FOLDER}/run.py`); {MARK}, last present in commit `0000000`.\n"  # history
        f"spike row a holds; the spike proved it\n"                          # line 3: the spike as an event
        f"raw: {FOLDER}-raw/P/row-a.json; ~/.cache/ade-{FOLDER}/P\n"         # line 4: other folders
        f"see {FOLDER}/vendor/VENDOR.md\n", encoding="utf-8")                # line 5: a pointer
    (tmp_path / "ade").mkdir()                                               # a second tree
    (tmp_path / "ade" / "m.py").write_text(f'"""From `{FOLDER}/pty_proc.py`."""\n', encoding="utf-8")  # a docstring
    assert pointers(tmp_path) == ["ade/m.py:1", "docs/a.md:1", "docs/a.md:5"]  # the three pointers, nothing else
