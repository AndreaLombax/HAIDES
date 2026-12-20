"""The scene `pane`: the rows a pane meets on real sessions, made up, as the browser checks of part
1b read them. In process: nothing is served, no pty is opened."""
import asyncio                                                               # the fakes' coroutines

import pytest                                                                # an expected refusal

from tests.fakes import app                                                  # the fake composition
from tests.fakes.scenes import pane                                          # under test

KEYS = ["0000000a", "0000000b", "00000000-0000-4000-8000-0000000000b1", "0000000c", "0000000d", "0000000e",
        "0000000f", "00000011", "00000012", "00000013"]                      # the ten rows' keys, written out


def prepared(tmp_path):
    """The fake app's adapters, with the scene's changes."""
    adapters = app.fake_adapters(tmp_path, home=app.FIXTURE_HOME)            # the app's fakes
    pane.prepare(adapters, tmp_path)                                         # the scene
    return adapters                                                          # changed


def test_the_ten_rows_and_their_kinds(tmp_path):
    # Catches: a scene that lists fewer kinds of row than the pane checks need (an asleep row with a process, an
    # interactive row with an id, a gone folder that exists on the fake disk).
    adapters = prepared(tmp_path)                                            # the scene's fakes
    listed = asyncio.run(adapters.cli.list_raw("/home/user"))                # one read
    assert [e.get("id") or e["sessionId"] for e in listed] == KEYS           # in this order
    by_key = {e.get("id") or e["sessionId"]: e for e in listed}              # each row
    assert "pid" not in by_key["0000000b"] and by_key["0000000b"]["kind"] == "background"  # asleep
    assert by_key[KEYS[2]]["kind"] == "interactive" and "id" not in by_key[KEYS[2]]  # elsewhere
    assert by_key["0000000e"]["waitingFor"] == "permission prompt"           # needs you
    assert by_key["0000000c"]["cwd"] == "/home/user/pane-gone"               # its folder …
    assert asyncio.run(adapters.fs.resolve("/home/user/pane-1")) == "/home/user/pane-1"  # … where the others exist
    with pytest.raises(OSError):                                             # … is not on the disk
        asyncio.run(adapters.fs.resolve("/home/user/pane-gone"))
    assert adapters.store.settings == {"poll_visible_s": 1.0}                # read every second


def test_the_flipping_row_changes_its_words_each_second_until_stopped(tmp_path):
    # Catches: a scene whose «pushes while the person clicks» never push (the same words at each read).
    flip = {s: next(e for e in pane.entries(True, s) if e.get("id") == "0000000d") for s in (1, 2)}  # two seconds
    assert (flip[1]["waitingFor"], flip[2]["waitingFor"]) == ("permission prompt", "input needed")  # other words
    assert flip[1]["state"] == flip[2]["state"] == "blocked"                 # the same group: its place is kept
    adapters = prepared(tmp_path)                                            # the scene's fakes
    asyncio.run(adapters.cli.stop("0000000d", "/home/user/pane-1"))          # stopped
    stopped = next(e for e in asyncio.run(adapters.cli.list_raw("/home/user")) if e.get("id") == "0000000d")
    assert "pid" not in stopped and stopped["state"] == "stopped"            # no process, still words
    assert asyncio.run(adapters.cli.stop("0000000a", "/home/user/pane-1")).code == 1  # any other: refused
    asyncio.run(adapters.cli.respawn("0000000d", "/home/user/pane-1"))       # runs again
    assert "pid" in next(e for e in asyncio.run(adapters.cli.list_raw("/home/user")) if e.get("id") == "0000000d")


def test_the_gone_folder_and_the_launch_that_cannot_start_are_refused_before_any_child(tmp_path):
    # Catches: a scene pty that starts a child for the gone folder (the card «Could not attach» never shows).
    adapters = prepared(tmp_path)                                            # the scene's fakes
    for argv, cwd in ((("claude", "attach", "0000000c"), "/home/user/pane-gone"),
                      (("claude", "--bg", "--settings", "{}"), "/home/user/pane-nolaunch")):
        with pytest.raises(FileNotFoundError):                               # refused as the system refuses it
            asyncio.run(adapters.new_pty().open(argv, cwd, {}, 80, 24))      # no child started
