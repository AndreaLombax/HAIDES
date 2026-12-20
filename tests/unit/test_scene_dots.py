"""The scene `dots`: one row for each kind of dot, in one folder. In process: nothing is served. Every
value is written out here, never taken from the scene's code.
"""
import asyncio                                                               # the fakes' coroutines

from tests.fakes import app                                                  # the fake composition
from tests.fakes.scenes import dots                                          # under test


def test_six_rows_one_for_each_dot(tmp_path):
    # Catches: a scene that lacks one of the dots the browser check reads (the idle `working` pair, the one row that
    # needs approval, a row with no process, the interactive one), or a field of the recorded shape left wrong.
    adapters = app.fake_adapters(tmp_path, home=app.FIXTURE_HOME)            # the app's fakes
    dots.prepare(adapters, tmp_path)                                         # the scene
    listed = asyncio.run(adapters.cli.list_raw("/home/user"))                # one read
    pairs = [(e["kind"], e.get("state"), e.get("status"), "pid" in e, e.get("waitingFor")) for e in listed]
    assert pairs == [("background", "blocked", "waiting", True, "permission prompt"),
                     ("background", "working", "busy", True, None),
                     ("background", "working", "idle", True, None),
                     ("background", "done", "idle", True, None),
                     ("background", "stopped", None, False, None),
                     ("interactive", None, None, True, None)]                # in this order
    assert all(e["cwd"] == "/home/user/dots" for e in listed)                # one folder
    assert asyncio.run(adapters.fs.resolve("/home/user/dots")) == "/home/user/dots"  # it exists
    assert adapters.store.settings == {"poll_visible_s": 1.0}                # read every second
