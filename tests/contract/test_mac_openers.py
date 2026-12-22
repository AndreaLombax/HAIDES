"""Contract of the second host's openers (`adapters/macos/browser`, `file_manager`, `default_app`): the system's `open`
is a stand-in written in a folder of the test's own and named in its full path's place, so no window, Finder or
program can open; each call is recorded. Every one of them runs on either host: only the stand-in is started."""
import os                                                                    # the execute bit
import threading                                                             # the reapers
from pathlib import Path                                                     # what is shown or opened

import pytest                                                                # fixtures, the typed errors

from ade.adapters import spawn                                               # the reapers' name
from ade.adapters.browser import BrowserError                                # the first host's error, kept
from ade.adapters.default_app import FOLDER, PROGRAM, DefaultAppError         # the first host's words, kept
from ade.adapters.file_manager import FileManagerError                       # the first host's error, kept
from ade.adapters.macos import browser, default_app, file_manager            # under test
from tests.contract.standins import calls, standin, wait_until               # stand-in programs

URL = "http://127.0.0.1:1/made-up-code"                                     # a made-up one-time address
CHROME = ["-n", "-a", "Google Chrome", "--args", f"--app={URL}"]             # the first app-mode line
CHROMIUM = ["-n", "-a", "Chromium", "--args", f"--app={URL}"]                # the second


def no_reaper_left() -> bool:
    """True when every reaper thread has ended: each process started apart was waited for."""
    return not any(t.name == spawn.REAPER_NAME and t.is_alive() for t in threading.enumerate())


@pytest.fixture
def opener(tmp_path, monkeypatch):
    """`open`'s stand-in, named in each module's place; `make(rules=…, **default)` writes it, its record returned."""
    folder, record = tmp_path / "bin", tmp_path / "open.jsonl"               # the stand-in and its record
    folder.mkdir()                                                           # nothing else in it
    for module in (browser, default_app, file_manager):                      # each names the system's opener
        monkeypatch.setattr(module, "OPENER", str(folder / "open"))          # restored after the test

    monkeypatch.setattr(default_app, "XATTR", str(tmp_path / "no-xattr"))     # none by default: no real `xattr`

    def make(**spec):
        standin(folder, "open", record=record, **spec)                       # written as the test says
        return record                                                        # its calls
    return make


def argvs(record: Path) -> list[list[str]]:
    """The arguments of every call recorded, in order."""
    return [c["argv"] for c in calls(record)]                                # as received


def test_chrome_opens_an_app_window_and_nothing_else_starts(opener):
    # Catches: a tab instead of an app window, the url split or quoted, Chromium or the default browser also asked.
    record = opener()                                                        # `open` finds every application
    browser.MacBrowser().open_window(URL)                                    # returns once `open` answered
    assert wait_until(lambda: argvs(record) == [CHROME]) and wait_until(no_reaper_left)  # one line, reaped


def test_no_chrome_known_falls_to_the_default_browser(opener):
    # Catches: a silent nothing where the system knows no Chrome (`open -a` answers 1), or the order turned around.
    record = opener(rules={"-n": {"code": 1, "stderr": "Unable to find application"}})  # no such application
    browser.MacBrowser().open_window(URL)                                    # both names, then the default
    assert wait_until(lambda: argvs(record) == [CHROME, CHROMIUM, [URL]]) and wait_until(no_reaper_left)


def test_an_address_that_is_not_http_starts_nothing(opener):
    # Catches: a `file:` or a scheme of an application handed to `open`, which would open it.
    record = opener()                                                        # would record anything started
    for url in ("file:///etc/passwd", "x-apple.systempreferences:", f"{URL} --args"):  # refused, each
        with pytest.raises(BrowserError):                                    # the first host's refusal
            browser.MacBrowser().open_window(url)                            # nothing starts
        with pytest.raises(BrowserError):                                    # the default browser's too
            browser.open_default(url)                                        # nothing starts
    assert calls(record) == []                                               # no process at all


def test_finder_selects_the_item(opener):
    # Catches: the folder opened instead of the item selected, or the path given in a form `open` reads otherwise.
    record = opener()                                                        # `open -R` answers 0
    assert file_manager.MacFileManager("/Users/made").reveal(Path("/Users/made/p/app.py")) == "item"
    assert argvs(record) == [["-R", "/Users/made/p/app.py"]]                 # the one line


def test_finder_that_cannot_select_opens_the_folder(opener):
    # Catches: an error where the folder could still be shown, or the file itself handed to `open`.
    record = opener(rules={"-R": {"code": 1}})                               # nothing selected
    assert file_manager.MacFileManager("/Users/made").reveal(Path("/Users/made/p/app.py")) == "folder"
    assert wait_until(lambda: argvs(record) == [["-R", "/Users/made/p/app.py"], ["-R", "/Users/made/p"]])


def test_the_fallback_never_opens_a_folder_that_is_a_bundle(opener):
    # Catches: `open <parent>` for a parent named `Made.app`, which the system would launch.
    record = opener(rules={"-R": {"code": 1}})                               # nothing selected
    assert file_manager.MacFileManager("/Users/made").reveal(Path("/Users/made/Made.app/x.py")) == "folder"
    assert wait_until(lambda: argvs(record) == [["-R", "/Users/made/Made.app/x.py"], ["-R", "/Users/made/Made.app"]])


def test_finder_refuses_a_relative_path_and_a_missing_open(tmp_path, monkeypatch):
    # Catches: a relative path read from the backend's own folder, or no `open` taken for a shown folder.
    with pytest.raises(ValueError):                                          # before any process
        file_manager.MacFileManager("/Users/made").reveal(Path("p/app.py"))  # relative
    monkeypatch.setattr(file_manager, "OPENER", str(tmp_path / "absent"))    # no such program
    with pytest.raises(FileManagerError, match="absent"):                    # named
        file_manager.MacFileManager("/Users/made").reveal(Path("/Users/made/p/app.py"))


def test_a_document_opens_in_its_program(opener, tmp_path):
    # Catches: a document handed to the text editor, or its suffix in capitals not recognised.
    record = opener()                                                        # opens everything
    image = tmp_path / "Shot.PNG"                                            # media, binary
    image.write_bytes(b"\x89PNG\0\0")                                       # a NUL among its bytes
    default_app.MacDefaultApp().open(image)                                  # its program
    assert wait_until(lambda: argvs(record) == [[str(image)]]) and wait_until(no_reaper_left)


@pytest.mark.parametrize("name, mode", [("tool.py", 0o644), ("run.sh", 0o755), ("a.term", 0o644),
                                        ("a.terminal", 0o644), ("hook", 0o755), ("notes.md", 0o644)])
def test_text_opens_in_the_text_editor(name, mode, opener, tmp_path):
    # Catches: text handed to the program its suffix names (Python Launcher, a terminal), which would run it.
    record = opener()                                                        # opens everything
    path = tmp_path / name                                                   # text of any name
    path.write_text("#!/bin/sh\necho made-up\n")                            # a script's lines
    os.chmod(path, mode)                                                     # with or without an execute bit
    default_app.MacDefaultApp().open(path)                                   # the text editor
    assert wait_until(lambda: argvs(record) == [["-t", str(path)]]) and wait_until(no_reaper_left)


@pytest.mark.parametrize("name", ["a.zip", "a.dmg", "a.iso", "a.cer", "a.TERMINAL"])
def test_a_binary_of_another_type_is_refused(name, opener, tmp_path):
    # Catches: an archive, image, certificate or launcher that is not text handed to the system's handler.
    record = opener()                                                        # would record anything started
    path = tmp_path / name                                                   # a plain file, no execute bit
    path.write_bytes(b"PK\3\4\0made-up")                                    # a NUL byte: not text
    with pytest.raises(DefaultAppError, match=default_app.UNOPENED_TYPE):    # this host's word
        default_app.MacDefaultApp().open(path)                               # nothing starts
    assert calls(record) == []                                               # no process at all


def test_a_bookmark_is_refused_whatever_its_name(opener, tmp_path):
    # Catches: a Finder alias (`open` follows it to its target) passed as a text file.
    record = opener()                                                        # would record anything started
    path = tmp_path / "readme.txt"                                           # looks like text
    path.write_bytes(b"book\0\0\0\0mark" + b"\0" * 20)                      # a bookmark file's magic
    with pytest.raises(DefaultAppError, match=PROGRAM):                      # the first host's word
        default_app.MacDefaultApp().open(path)                               # nothing starts
    assert calls(record) == []                                               # no process at all


ALIAS = " ".join(["00"] * 8 + ["80", "00"] + ["00"] * 6 + ["00"] * 16)       # FinderInfo with kIsAlias
PLAIN = " ".join(["00"] * 32)                                                # FinderInfo with flags 00 00


@pytest.mark.parametrize("spec, refused", [({"stdout": ALIAS + "\n"}, True), ({"stdout": PLAIN + "\n"}, False),
                                           ({"code": 1, "stderr": "No such xattr"}, False),
                                           ({"stdout": "zz"}, False)],
                         ids=["alias", "flags-zero", "no-attribute", "not-hex"])
def test_the_finder_flags_decide_an_alias(spec, refused, opener, tmp_path, monkeypatch):
    # Catches: an alias with no bookmark magic followed by `open`, or a plain file refused for a failed `xattr`.
    record = opener()                                                        # would record anything started
    monkeypatch.setattr(default_app, "XATTR", str(standin(tmp_path / "x", "xattr", **spec)))  # the stand-in
    path = tmp_path / "plain.txt"                                            # text
    path.write_text("made-up\n")                                             # made
    if refused:                                                              # an alias
        with pytest.raises(DefaultAppError, match=PROGRAM):                  # the first host's word
            default_app.MacDefaultApp().open(path)                           # nothing starts
        assert calls(record) == []                                           # no process at all
    else:                                                                    # not one by this signal
        default_app.MacDefaultApp().open(path)                               # opened as text
        assert wait_until(lambda: argvs(record) == [["-t", str(path)]]) and wait_until(no_reaper_left)


def test_an_application_bundle_is_a_folder(opener, tmp_path):
    # Catches: an `.app` bundle handed to `open`, which would start it.
    record = opener()                                                        # would record anything started
    bundle = tmp_path / "Made.app"                                           # a bundle is a folder
    bundle.mkdir()                                                           # made
    with pytest.raises(DefaultAppError, match=FOLDER):                       # the first host's refusal
        default_app.MacDefaultApp().open(bundle)                             # nothing starts
    assert calls(record) == []                                               # no process at all


def test_an_open_that_answers_a_failure_is_said(opener, tmp_path):
    # Catches: a failure of `open` taken for «opened», or said without its code.
    opener(code=1)                                                           # no program for it
    path = tmp_path / "data.bin"                                             # a plain file
    path.write_text("made-up\n")                                             # made
    with pytest.raises(DefaultAppError, match="answered 1"):                 # in words carrying the code
        default_app.MacDefaultApp().open(path)                               # said
