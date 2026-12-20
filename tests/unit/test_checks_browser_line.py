"""The browser checks' command line (`tests/e2e/cdp.py`): with `ADE_TEST_BROWSER` unset, headless Chrome from the
Flatpak, the line written out below, byte for byte, and its profile removed from the Flatpak's own `/tmp` at the
end; set to an executable, that executable with the same flags, and nothing of the Flatpak's.

No browser starts here: the process start is replaced by one that records the line and refuses to run.
"""
import asyncio                                                               # the harness's coroutines

import pytest                                                                # monkeypatch, raises

from tests.e2e import cdp                                                    # under test

VARIABLE = "ADE_TEST_BROWSER"                                                # the one variable that names the browser
# The flags after the program, written out: what the line must hold whichever browser starts
FLAGS = ["--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check", "--disable-extensions",
         "--mute-audio", "--remote-debugging-address=127.0.0.1",
         "--enable-unsafe-swiftshader"]                                      # software WebGL: given only when asked


class Refused(Exception):
    """Raised by the recording start: the line is read, and nothing runs."""


def line_started(monkeypatch, chrome: cdp.Chrome) -> "list[str]":
    """The command line `chrome.start()` hands to the process start, read without starting anything."""
    seen: "list[list[str]]" = []                                             # each line asked for

    async def record(*argv, **options):                                      # stands for the process start
        seen.append(list(argv))                                              # the line, as given
        raise Refused()                                                      # nothing runs

    monkeypatch.setattr(cdp.asyncio, "create_subprocess_exec", record)      # restored after the test
    with pytest.raises(Refused):                                             # start stops at the process
        asyncio.run(chrome.start())
    assert len(seen) == 1                                                    # one start, one line
    return seen[0]                                                           # the line


def tail(chrome: cdp.Chrome) -> "list[str]":
    """What follows the flags on every line: the profile, the debugging port, the empty page."""
    return [f"--user-data-dir={chrome.profile}", f"--remote-debugging-port={chrome.port}", "about:blank"]


def test_unset_the_line_is_the_flatpaks_byte_for_byte(monkeypatch, tmp_path):
    # Catches: a default that moved off the Flatpak, a flag added, dropped or moved, or the profile not passed.
    monkeypatch.delenv(VARIABLE, raising=False)                              # unset
    chrome = cdp.Chrome(tmp_path / "profile")                                # the harness's own constructor
    assert line_started(monkeypatch, chrome) == [
        "flatpak", "run", "com.google.Chrome", *FLAGS, *tail(chrome)]        # today's line


def test_an_empty_value_counts_as_unset(monkeypatch, tmp_path):
    # Catches: an empty program name handed to the process start (an error far from its cause).
    monkeypatch.setenv(VARIABLE, "")                                         # set, but empty
    chrome = cdp.Chrome(tmp_path / "profile")                                # read at construction
    assert line_started(monkeypatch, chrome)[:3] == ["flatpak", "run", "com.google.Chrome"]  # the Flatpak


@pytest.mark.parametrize("value", ["google-chrome", "/opt/made-up/chrome"])
def test_set_the_named_executable_starts_with_the_same_flags(value, monkeypatch, tmp_path):
    # Catches: the variable ignored, a name and a path told apart, the Flatpak's words kept in front, or a flag
    # added by guess (a sandbox switch least of all).
    monkeypatch.setenv(VARIABLE, value)                                      # a name on the PATH, or a path
    chrome = cdp.Chrome(tmp_path / "profile")                                # read at construction
    assert line_started(monkeypatch, chrome) == [value, *FLAGS, *tail(chrome)]  # that program, the same flags


def test_a_generic_variable_never_moves_the_checks(monkeypatch, tmp_path):
    # Catches: the checks moved off the Flatpak by a variable a machine sets for other tools.
    monkeypatch.delenv(VARIABLE, raising=False)                              # the app's own variable unset
    monkeypatch.setenv("CHROME_BIN", "/usr/bin/made-up-chrome")              # a generic one set
    chrome = cdp.Chrome(tmp_path / "profile")                                # read at construction
    assert line_started(monkeypatch, chrome)[0] == "flatpak"                 # still the Flatpak


@pytest.mark.parametrize(("value", "removed"), [(None, True), ("google-chrome", False)])
def test_the_flatpaks_copy_is_removed_only_for_the_flatpak(value, removed, monkeypatch, tmp_path):
    # Catches: a profile left in the Flatpak's memory-backed `/tmp` (it fills, and no Flatpak app starts), or that
    # removal run for a browser that keeps its profile where it was given.
    if value is None:                                                        # the default browser
        monkeypatch.delenv(VARIABLE, raising=False)                          # unset
    else:                                                                    # a named one
        monkeypatch.setenv(VARIABLE, value)                                  # set
    asked: "list[object]" = []                                               # each removal asked for
    monkeypatch.setattr(cdp, "remove_sandbox_copy", lambda profile: asked.append(profile))  # recorded, not run
    chrome = cdp.Chrome(tmp_path / "profile")                                # nothing started
    asyncio.run(chrome.close())                                              # nothing to end but the cleaning
    assert asked == ([tmp_path / "profile"] if removed else [])              # for the Flatpak only
