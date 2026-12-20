"""Confinement of reads, through the command table: `file-diff` on a path that leaves the checkout once its
links are followed is refused, and nothing outside the checkout is read or handed to git. A new file, so that it
does not meet the access tests of `test_access.py`.
"""
import asyncio                                                               # the table is async

from ade.usecases.commands.table import PAGE_CALLER                          # a page's command
from tests.usecases.changes_rig import NUMSTAT, REV_PARSE, ROOT, STATUS, located, status, untracked  # scripted git
from tests.usecases.rig import Rig, entry                                    # the real wiring over the fakes

OUTSIDE = "/home/user/elsewhere"                                             # another folder of the made-up disk


def recording(fs) -> list:
    """Record every path the fake disk is asked to read as text; the list, for the test."""
    reads, read = [], fs.read_text                                           # what was read; the fake's own read

    async def read_text(path, max_bytes):
        """Recorded, then read."""
        reads.append(path)                                                   # every read, in order
        return await read(path, max_bytes)                                   # as the fake reads it
    fs.read_text = read_text                                                 # the use case calls it by attribute
    return reads                                                             # read by the test


def test_reads_confined_after_resolving_links(tmp_path):
    # Catches: a path checked lexically before its links are followed (a link inside the checkout that points
    # outside would be read), a climbing or absolute path let through, or an outside file handed to git.
    async def body():
        rig = Rig(tmp_path, [entry("0000000a")])                             # one session in project-1
        fs, git = rig.adapters.fs, rig.adapters.git                          # the fakes of the real wiring
        fs.add_file(f"{OUTSIDE}/secret.txt", "not the session's\n")          # a file outside the checkout
        fs.add_file(f"{ROOT}/notes.txt", "mine\n")                           # a file inside
        fs.add_link(f"{ROOT}/out", f"{OUTSIDE}/secret.txt")                  # a link that leaves
        fs.add_link(f"{ROOT}/away", OUTSIDE)                                 # a folder link that leaves
        fs.add_link(f"{ROOT}/in", "notes.txt")                               # a link that stays inside
        git.answer(*REV_PARSE, stdout=located(ROOT))                         # project-1 is a checkout
        git.answer(*STATUS, "--", ":(literal)notes.txt", stdout=status(untracked(b"notes.txt")))
        git.answer(*NUMSTAT, stdout=b"")                                     # no tracked change
        reads = recording(fs)                                                # every text read
        await rig.sessions.poll_once()                                       # the row
        ask = lambda path: rig.table.call("file-diff", {"session": "0000000a", "path": path}, PAGE_CALLER)
        for path in ("out", "away/secret.txt", "../elsewhere/secret.txt", f"{OUTSIDE}/secret.txt",
                     "notes.txt/../../elsewhere/secret.txt", "gone/../../elsewhere/secret.txt"):
            answer = await ask(path)                                         # each a way out
            assert answer["ok"] is False, path                               # refused
            assert answer["error"] == "outside the checkout", answer         # and why, without the root
        assert reads == []                                                   # nothing was read
        assert {call[1] for call in git.calls} == {"rev-parse"}              # git was asked where, never about a file
        inside = await ask("in")                                             # a link that stays inside
        assert inside == {"ok": True, "result": {"path": "notes.txt", "cut": False, "more": None, "note": None,
                                                 "lines": [{"kind": "+", "old": None, "new": 1, "text": "mine",
                                                            "pieces": [["", "mine"]]}]}}
        assert reads == [f"{ROOT}/notes.txt"]                                # read where the link leads, inside
    asyncio.run(body())
