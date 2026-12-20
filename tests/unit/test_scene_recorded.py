"""The scene `recorded`: two sessions the last run recorded open that the list leaves out, the listed rows
around them, a resume held until `GO` lets it go. In process: nothing is served, no pty is opened."""
import asyncio                                                               # the fakes' coroutines

from ade.model.record import OPEN                                            # what the last run wrote
from tests.fakes import app                                                  # the fake composition
from tests.fakes.scenes import recorded                                      # under test
from tests.fakes.scenes.recorded import (DONE, GO, LOST_BG, LOST_BG_SID, LOST_I_SID, WOKEN_I, WORKS,  # its rows
                                         FOLDER)


def prepared(tmp_path):
    """The fake app's adapters, with the scene's changes."""
    adapters = app.fake_adapters(tmp_path, home=app.FIXTURE_HOME)            # the app's fakes
    recorded.prepare(adapters, tmp_path)                                     # the scene
    return adapters                                                          # changed


def test_two_open_entries_are_recorded_and_not_listed(tmp_path):
    # Catches: a scene whose lost sessions are listed (nothing would be drawn) or not recorded open (nothing lost).
    adapters = prepared(tmp_path)                                            # the scene's fakes
    listed = asyncio.run(adapters.cli.list_raw("/home/user"))                # one read
    assert [e["id"] for e in listed] == [WORKS, DONE, GO] and "pid" not in listed[1]  # DONE not running
    entries = adapters.record.record.entries                                 # what the last run wrote
    assert {s: (e.id, e.kind, e.state, e.cwd) for s, e in entries.items()} == {
        LOST_BG_SID: (LOST_BG, "background", OPEN, FOLDER), LOST_I_SID: (None, "interactive", OPEN, FOLDER)}
    assert adapters.store.settings == {"poll_visible_s": 1.0}                # read every second


def test_a_resume_is_held_until_go_and_lists_its_conversation_again(tmp_path):
    # Catches: a resume that never waits (the waking card unseen), or one that lists the wrong row.
    async def body():
        adapters = prepared(tmp_path)                                        # the scene's fakes
        cli = adapters.cli                                                   # the scene's `claude`
        task = asyncio.ensure_future(cli.resume(LOST_I_SID, FOLDER, {}))     # held
        await asyncio.sleep(0.2)                                             # it waits
        held = task.done()
        await cli.respawn(GO, FOLDER)                                        # let go
        result = await asyncio.wait_for(task, 2)                             # then answered
        await cli.respawn(GO, FOLDER)                                        # one more
        await cli.resume(LOST_BG_SID, FOLDER, {})                            # the background one
        return held, result.code, [(e["id"], e["sessionId"], e["state"]) for e in await cli.list_raw("/home/user")][3:]
    held, code, woken = asyncio.run(body())
    assert held is False and code == 0
    assert woken == [(WOKEN_I, LOST_I_SID, "blocked"), (LOST_BG, LOST_BG_SID, "blocked")]
