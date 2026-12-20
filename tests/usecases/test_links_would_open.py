"""`Links.would_open` behind `link`: what `open-link` would open for a string of the
screen, with the same check and nothing opened: a file inside the selected session's checkout, an http(s) address;
None for what `open-link` refuses. Expected values are written out here."""
from ade.usecases.links import Links                                         # under test
from tests.fakes.browser import FakeBrowser                                  # opens nothing, keeps the addresses
from tests.fakes.file_manager import FakeFileManager                         # shows nothing
from tests.usecases.test_links import Listed                                 # the rows of the last poll
from tests.usecases.tree_rig import TreeRig, make_row, run                   # a checkout in memory, a hub


def test_what_a_click_would_open_and_nothing_opened():
    """A file there, an address, and four refusals; the view, the file pane and the browser untouched."""
    # Catches: an underline on a string `open-link` refuses, or a read that opens something (the file pane, the
    # browser) while the pointer only rests on it.
    rig, row = TreeRig(), make_row()                                         # a checkout in memory
    rig.fs.add_file("src/app.py", "a\n")                                     # one file
    rig.select(row)                                                          # its session selected
    browser = FakeBrowser()                                                  # keeps what it would open
    links = Links(rig.hub, Listed(row), rig.changes, browser, FakeFileManager())  # as `link` builds it
    before = rig.hub.state()["view"]                                         # the view now
    assert run(links.would_open('"src/app.py:12:3",')) == {"kind": "file", "target": "src/app.py"}
    assert run(links.would_open("https://made-up.invalid/guide")) == {"kind": "browser",
                                                                      "target": "https://made-up.invalid/guide"}
    for refused in ("src/missing.py", "../outside.txt", "made-up-word", "ftp://made-up.invalid/x"):  # not opened
        assert run(links.would_open(refused)) is None, refused
    assert rig.hub.state()["view"] == before and browser.opened == []        # nothing opened, nothing shown


def test_a_path_with_no_session_selected_is_none():
    """No session selected: a path names nothing to open; an address still would."""
    # Catches: a path underlined where `open-link` would answer «no session is selected».
    rig = TreeRig()                                                          # nothing selected
    links = Links(rig.hub, Listed(), rig.changes, FakeBrowser(), FakeFileManager())  # no row listed
    assert run(links.would_open("src/app.py")) is None
    assert run(links.would_open("http://made-up.invalid/")) == {"kind": "browser", "target": "http://made-up.invalid/"}
