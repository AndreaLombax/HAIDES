"""`Changes.root` and `Changes.confine`: the checkout git names (links resolved), or the folder outside a
repository; a path is answered relative to it only after every link was followed, a deleted file included.
"""
import asyncio                                                               # the use case is async

import pytest                                                                # cases and refusals

from ade.model.paths import OutsideRoot                                      # the refusal
from ade.adapters.git_reader import GitResult                                # a scripted failure
from tests.usecases.changes_rig import REV_PARSE, ROOT, DiffRig, edit, jsonl, located, ordinary  # the rig

REAL = "/var/home/user/project-1"                                            # where `/home` really is, on such a machine


def confined(path: str, rig: "DiffRig | None" = None) -> str:
    """`confine` of `path` for the rig's session in project-1 (a checkout, git says)."""
    rig = rig or linked()                                                    # the default disk
    return asyncio.run(rig.changes.confine(rig.session(), path))             # relative, or refused


def linked() -> DiffRig:
    """A checkout with a file, a deleted file's folder, links in and out, and a link to nowhere."""
    rig = DiffRig()                                                          # project-1, in memory
    rig.repository()                                                         # a checkout, nothing changed
    rig.fs.add_file("src/a.py", "a\n")                                       # a file
    rig.fs.add_dir("docs")                                                   # a folder whose file was deleted
    rig.fs.add_file("/home/user/elsewhere/secret.txt", "x\n")                # outside the checkout
    rig.fs.add_link("in", "src/a.py")                                        # stays inside
    rig.fs.add_link("out", "/home/user/elsewhere/secret.txt")                # leaves
    rig.fs.add_link("nowhere", "/home/user/elsewhere/gone.txt")              # leads to nothing
    return rig                                                               # for the cases


@pytest.mark.parametrize("path, expected", [
    ("src/a.py", "src/a.py"),                                                # relative
    (f"{ROOT}/src/a.py", "src/a.py"),                                        # absolute, inside
    ("in", "src/a.py"),                                                      # a link inside: where it leads
    ("docs/deleted.md", "docs/deleted.md"),                                  # a deleted file: its folder exists
    ("gone/folder/deleted.md", "gone/folder/deleted.md"),                    # a deleted file in a deleted folder
    ("src/./a.py", "src/a.py"),                                              # one spelling
    ("", None), ("a\0b", None), ("../elsewhere/secret.txt", None),           # empty; not one path; a climb
    ("/home/user/elsewhere/secret.txt", None), ("out", None),                # absolute outside; a link out
    ("nowhere", None), ("gone/../../elsewhere/secret.txt", None),            # a link to nothing; a climb past nothing
])
def test_confine_after_links(path, expected):
    # Catches: a path judged as written instead of where its links lead (a link out read, a link in refused), a
    # deleted file refused because it is not on disk, or a dangling link placed inside without being followed.
    if expected is None:                                                     # a way out
        with pytest.raises(OutsideRoot):                                     # refused, typed
            confined(path)
    else:                                                                    # inside
        assert confined(path) == expected                                    # relative to the root


def test_root_resolves_links_and_reads_through_either_spelling():
    # Catches: a root compared as written where `/home` is a link (`/var/home`): every path read through the other
    # spelling would be refused, or one outside accepted.
    rig = DiffRig(REAL)                                                      # the checkout where it really is
    rig.fs.add_link("/home", "/var/home")                                    # the machine's link
    rig.fs.add_file("src/a.py", "a\n")                                       # a file
    rig.git.answer(*REV_PARSE, stdout=located(REAL))                         # git prints the resolved root
    row = rig.session(cwd=ROOT)                                              # the row spells it through the link
    assert asyncio.run(rig.changes.root(row)) == REAL                        # resolved
    assert confined(f"{ROOT}/src/a.py", rig) == "src/a.py"                   # through the link
    assert confined(f"{REAL}/src/a.py", rig) == "src/a.py"                   # as it really is
    assert rig.git.calls[0][0] == ROOT                                       # git ran in the folder as written


def test_touched_paths_spelled_through_a_link_join_the_first_group():
    # Catches: the transcript's paths (`/home/…`, as the session's folder is spelled) compared with the root git
    # prints (`/var/home/…`): every file the session edited would fall into «other changes», its counts +0, and
    # its subagents counted as working elsewhere.
    async def body():
        rig = DiffRig(REAL)                                                  # the checkout where it really is
        rig.fs.add_link("/home", "/var/home")                                # the machine's link
        rig.fs.add_dir("src")                                                # the session's folder, under the root
        rig.repository(ordinary(b"src/a.py"), ordinary(b"README.md"), root=REAL, prefix="src/",
                       numstat=b"3\t1\tsrc/a.py\x002\t0\tREADME.md\x00")     # git prints the resolved root
        row = rig.session(cwd=f"{ROOT}/src")                                 # the row's folder, through the link
        main = rig.wrote(row, f"{ROOT}/src/a.py", cwd=f"{ROOT}/src")         # the transcript's spelling
        rig.reader.add_subagent(main, "a1", jsonl(edit(f"{ROOT}/README.md", cwd=ROOT)), {})  # a subagent, inside
        panel = await rig.changes.groups(row)                                # the Diff tab
        assert [f["path"] for f in panel["first"]] == ["src/a.py", "README.md"] and panel["listed"] == []
        assert panel["counts"] == {"added": 5, "removed": 1}                 # both the session's
    asyncio.run(body())


def test_root_outside_a_repository_and_when_git_fails():
    # Catches: a folder outside any repository (or one git cannot read) given no root, so that nothing of it can
    # be read; or a root wider than the folder.
    rig = DiffRig()                                                          # git: «not a git repository»
    rig.fs.add_dir("sub")                                                    # the session's folder
    row = rig.session(cwd=f"{ROOT}/sub")                                     # inside project-1, which is no checkout
    assert asyncio.run(rig.changes.root(row)) == f"{ROOT}/sub"               # the folder itself
    rig.git.default = GitResult(128, b"", "fatal: detected dubious ownership in repository\n", False)
    assert asyncio.run(rig.changes.root(row)) == f"{ROOT}/sub"               # git failed: the folder, never wider
