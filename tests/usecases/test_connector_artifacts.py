"""A page the claude.ai artifacts connector published reaches Artifacts through the backend: its call and its result
written in two polls, as a running session writes them, pushed in `panels.artifacts` and answered by `artifacts`.
The lines are the recorded shape (`tests/fixtures/transcript-connector.json`); every value is made up.
"""
import asyncio                                                               # the tests' one event loop
import json                                                                  # transcript lines

from ade.usecases.commands.table import PAGE_CALLER                          # a page's commands
from tests.unit.model.test_transcript import recorded                       # the fixture's (kind, line) pairs
from tests.usecases.rig import Rig, entry                                    # the backend over the fakes

(_, CALL), (_, RESULT) = recorded("transcript-connector.json")              # the recorded call and its result
KEY, SESSION = "00000001", "00000000-0000-4000-8000-000000000001"            # the row and its conversation
PAGE = {"title": "Made-up page", "url": "https://claude.ai/artifact/MadeUpSlug0000000000"}  # what the result says


def test_a_publish_written_across_two_polls_is_pushed_and_answered(tmp_path):
    # Catches: a connector page that never reaches Artifacts because its call and its result were read in two polls
    # (the digest of each read sees one half), or a page pushed but not answered by `artifacts`.
    async def body():
        rig = Rig(tmp_path, entries=[entry(KEY)])                            # one running row
        path = rig.transcripts_reader.write(SESSION, json.dumps(CALL).encode() + b"\n")  # the call so far
        await rig.sessions.poll_once()                                       # the row listed
        await rig.table.call("select", {"session": KEY}, PAGE_CALLER)        # selected
        await rig.sessions.follow()                                          # re-rooted: the call read
        assert rig.hub.state()["panels"]["artifacts"] == []                  # no result yet: no page
        rig.transcripts_reader.append(path, json.dumps(RESULT).encode() + b"\n")  # the result, later
        await rig.sessions.poll_once()                                       # the next poll reads it
        assert rig.hub.state()["panels"]["artifacts"] == [PAGE]              # pushed
        assert await rig.table.call("artifacts", {"session": KEY}, PAGE_CALLER) == {"ok": True, "result": [PAGE]}
    asyncio.run(body())
