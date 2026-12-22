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
    assert wait_until(lambda: argvs(record) == [["-R", "/Users/made/p/app.py"], ["/Users/made/p"]])


def test_finder_refuses_a_relative_path_and_a_missing_open(tmp_path, monkeypatch):
    # Catches: a relative path read from the backend's own folder, or no `open` taken for a shown folder.
    with pytest.raises(ValueError):                                          # before any process
        file_manager.MacFileManager("/Users/made").reveal(Path("p/app.py"))  # relative
    monkeypatch.setattr(file_manager, "OPENER", str(tmp_path / "absent"))    # no such program
    with pytest.raises(FileManagerError, match="absent"):                    # named
        file_manager.MacFileManager("/Users/made").reveal(Path("/Users/made/p/app.py"))


def test_a_plain_file_opens_in_its_program_and_a_script_in_the_editor(opener, tmp_path):
    # Catches: a script that can run handed to `open` without `-t` (the system would run it in a terminal).
    record = opener()                                                        # opens everything
    plain, script = tmp_path / "notes.md", tmp_path / "hook"                 # one of each
    plain.write_text("# notes\n")                                            # a plain file
    script.write_text("#!/bin/sh\necho made-up\n")                           # text that can run
    os.chmod(script, 0o755)                                                  # its execute bit
    default_app.MacDefaultApp().open(plain)                                  # its program
    default_app.MacDefaultApp().open(script)                                 # the text editor
    assert argvs(record) == [[str(plain)], ["-t", str(script)]] and wait_until(no_reaper_left)


@pytest.mark.parametrize("name", ["run.command", "Run.TERMINAL", "setup.pkg", "disk.dmg", "site.webloc", "tool.jar"])
def test_a_launcher_of_the_system_is_refused(name, opener, tmp_path):
    # Catches: a file that the system would run, install, mount or follow handed to `open` (any case of its suffix).
    record = opener()                                                        # would record anything started
    path = tmp_path / name                                                   # a plain file, no execute bit
    path.write_text("made-up\n")                                             # its content does not matter
    with pytest.raises(DefaultAppError, match=PROGRAM):                      # the first host's word
        default_app.MacDefaultApp().open(path)                               # nothing starts
    assert calls(record) == []                                               # no process at all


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
