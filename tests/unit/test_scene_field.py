"""The scenes `field`, `table6` and `table7`: the folder field's made-up home and the folder table at
its bound and one past it. In process: nothing is served. Every value is written out here, never taken from the
scenes' code.
"""
import asyncio                                                               # the fakes' coroutines

from tests.fakes import app                                                  # the fake composition
from tests.fakes.scenes import field, table6, table7                         # under test


def listed(scene, tmp_path) -> tuple:
    """The scene's adapters, and its rows as one read of the list gives them: (folder, start)."""
    adapters = app.fake_adapters(tmp_path, home=app.FIXTURE_HOME)            # the app's fakes
    scene.prepare(adapters, tmp_path)                                        # the scene
    return adapters, [(e["cwd"], e["startedAt"]) for e in asyncio.run(adapters.cli.list_raw("/home/user"))]


def test_field_lists_seven_sessions_in_four_folders(tmp_path):
    # Catches: a scene whose counts or starts do not give the table's order (three, two, then the two single ones by
    # their latest start: `shop-app` after `billing-docs`), or a row that is running (a click would wake it).
    adapters, rows = listed(field, tmp_path)
    folders = [cwd for cwd, _start in rows]                                  # in the order listed
    assert {f: folders.count(f) for f in folders} == {"/home/user/work/billing-docs": 1, "/home/user/code/shop-app": 1,
                                                      "/home/user/old-docs/notes": 2, "/home/user/code/billing": 3}
    latest = {f: max(s for c, s in rows if c == f) for f in folders}         # each folder's latest start
    assert latest["/home/user/code/billing"] == max(latest.values())         # the latest start of all
    assert latest["/home/user/code/shop-app"] > latest["/home/user/work/billing-docs"]  # started after it
    assert all("pid" not in e for e in asyncio.run(adapters.cli.list_raw("/home/user")))  # none running


def test_field_puts_the_tables_home_on_the_disk(tmp_path):
    # Catches: a folder of the table missing (a completion test that reads nothing), or a file listed as a folder.
    adapters, _rows = listed(field, tmp_path)
    names = lambda path: sorted(asyncio.run(adapters.fs.list_folders(path)))  # the folders under a path
    assert names("/home/user") == ["Documents", "Downloads", "code", "eight", "nine", "old-docs", "tmp-a", "tmp-b",
                                   "work"]                                   # no file among them
    assert names("/home/user/code") == ["Docs-site", "billing", "billing-old", "shop-app"]
    assert names("/home/user/Documents") == ["Notebooks", "notes"] and names("/home/user/old-docs") == ["notes"]
    assert (len(names("/home/user/eight")), len(names("/home/user/nine"))) == (8, 9)


def test_table6_and_table7_hold_six_and_seven_folders_one_session_each(tmp_path):
    # Catches: a table scene with a repeated folder (the table would be one row shorter than its name says).
    for scene, count in ((table6, 6), (table7, 7)):                          # each scene
        _adapters, rows = listed(scene, tmp_path)
        assert len(rows) == count and len({cwd for cwd, _start in rows}) == count  # one session per folder
