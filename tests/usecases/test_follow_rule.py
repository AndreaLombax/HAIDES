"""The follow rule: at every poll the selected row's `name`, `cwd` and `sessionId` are taken from
the list again; a change re-roots every follower (transcript readers, diff, tree) and the title is the pushed row.
"""
import asyncio                                                               # the use cases are async
import json                                                                  # transcript lines

from ade.model.view import select                                            # the selection
from tests.usecases.rig import Rig, entry                                    # the real wiring over the fakes

SID_A = "00000000-0000-4000-8000-00000000000a"                               # row A's first conversation (rig.entry)
SID_A2 = "00000000-0000-4000-8000-0000000000a2"                              # after `/clear` or `/branch`


def recorder(rig, name):
    """Replace one follower's `follow` with one that records (name, cwd, session_id) of each row it is given."""
    calls = []                                                               # what it was rooted on, in order
    target = {"changes": rig.backend.changes, "tree": rig.backend.tree}[name]  # the use case

    async def follow(row):
        """Recorded instead of re-rooted (the followers' own work is not run here)."""
        calls.append(None if row is None else (row.name, row.cwd, row.session_id))  # what roots it
    target.follow = follow                                                   # `Sessions` calls it by attribute
    return calls                                                             # read by the test


def test_changed_name_cwd_session_id_reroot(tmp_path):
    # Catches: a follower kept on what was held when the session was opened (a renamed, moved or cleared session
    # showing the old title, tree, diff or transcript), or followers re-rooted at every poll for nothing.
    async def body():
        a, b = entry("0000000a"), entry("0000000b")                          # two sessions in one folder
        rig = Rig(tmp_path, [a, b])                                          # the real wiring
        diff, tree = recorder(rig, "changes"), recorder(rig, "tree")         # two followers, recorded
        link = {"type": "frame-link", "frameUrl": "https://example.invalid/new", "title": "made-up page"}
        rig.transcripts_reader.write(SID_A2, json.dumps(link).encode() + b"\n")  # only the new conversation has a page
        rig.hub.apply(lambda v: select(v, "0000000a"))                       # the person selects A
        await rig.sessions.poll_once()                                       # rooted on A
        await rig.sessions.poll_once()                                       # nothing changed
        a["name"] = "made-up renamed"                                        # `/rename`
        await rig.sessions.poll_once()
        title = next(r["name"] for r in rig.hub.state()["rows"] if r["key"] == "0000000a")  # A's pushed row
        assert title == "made-up renamed"                                    # the title is the pushed row
        a["cwd"] = "/home/user/project-1/sub"                                # `/cd`
        await rig.sessions.poll_once()
        assert rig.hub.state()["panels"]["artifacts"] == []                  # the first conversation published none
        a["sessionId"] = SID_A2                                              # `/clear` or `/branch`
        await rig.sessions.poll_once()
        assert rig.hub.state()["panels"]["artifacts"] == [{"title": "made-up page", "url": "https://example.invalid/new"}]
        rig.hub.apply(lambda v: select(v, "0000000b"))                       # another row
        await rig.sessions.poll_once()
        rig.cli.entries = [a]                                                # B is gone
        await rig.sessions.poll_once()
        await rig.sessions.poll_once()                                       # still gone: nothing new
        expected = [("made-up text 0000000a", "/home/user/project-1", SID_A),          # selected
                    ("made-up renamed", "/home/user/project-1", SID_A),                # renamed
                    ("made-up renamed", "/home/user/project-1/sub", SID_A),            # moved
                    ("made-up renamed", "/home/user/project-1/sub", SID_A2),           # a new conversation
                    ("made-up text 0000000b", "/home/user/project-1", "00000000-0000-4000-8000-00000000000b"),
                    None]                                                              # gone: emptied
        assert diff == expected and tree == expected                         # every follower, the same sequence
    asyncio.run(body())
