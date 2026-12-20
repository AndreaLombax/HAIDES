"""The scene `notices`: a list that a restart moves, so that the page's notification checks have
events to show. In process: nothing is served. Every value is written out here, never taken from the scene's code.
"""
import asyncio                                                               # the fakes' coroutines

from tests.fakes import app                                                  # the fake composition
from tests.fakes.scenes import notices                                       # under test


def states(adapters) -> list:
    """Each row's key, state and `waitingFor`, as one read lists them."""
    listed = asyncio.run(adapters.cli.list_raw("/home/user"))                # one read
    return [(e["id"], e["state"], e.get("waitingFor")) for e in listed]      # in the list's order


def test_a_restart_moves_a_row_to_its_next_state(tmp_path):
    # Catches: a scene whose rows never change (no event to show), one whose «needs you» or «finished» needs more than
    # one restart, or a hidden page that hears the list only every ten seconds.
    adapters = app.fake_adapters(tmp_path, home=app.FIXTURE_HOME)            # the app's fakes
    notices.prepare(adapters, tmp_path)                                      # the scene
    assert states(adapters) == [("00000051", "working", None), ("00000052", "working", None),
                                ("00000053", "done", None)]                  # all at rest
    asyncio.run(adapters.cli.respawn("00000051", "/home/user/notices"))      # the first row's restart
    asyncio.run(adapters.cli.respawn("00000052", "/home/user/notices"))      # the second's
    assert states(adapters) == [("00000051", "blocked", "permission prompt"), ("00000052", "done", None),
                                ("00000053", "done", None)]                  # needs approval; your turn
    asyncio.run(adapters.cli.respawn("00000051", "/home/user/notices"))      # again
    assert states(adapters)[0] == ("00000051", "working", None)              # working again
    assert adapters.store.settings == {"poll_visible_s": 1.0, "poll_hidden_s": 1.0}  # read every second, hidden too
    assert asyncio.run(adapters.fs.resolve("/home/user/notices")) == "/home/user/notices"  # the folder exists
