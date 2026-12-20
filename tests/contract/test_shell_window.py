"""Contract of `adapters.shell_window` and of `browser.open_default`: in the shell's mode the app's
own address goes to the parent as an `ADDRESS` line, any other `http(s)` address to the default browser, anything else
is refused as `Browser` refuses it. The opener is a recording one (no browser starts), or `xdg-open` stood in for in a
folder that is the whole PATH."""
import inspect                                                               # names and signatures
import threading                                                             # the reapers

import pytest                                                                # parametrised addresses

from ade.adapters import spawn                                               # the reapers' name
from ade.adapters.browser import Browser, BrowserError, open_default         # the same refusals; the opener
from ade.adapters.shell_window import ShellWindow                            # under test
from tests.contract.standins import calls, standin, wait_until               # stand-in programs
from tests.fakes.browser import FakeBrowser                                  # the recording opener
from tests.fakes.parent_link import FakeParentLink                           # the parent, a list
from tests.test_contracts import public_methods                              # the contract test's own reading

PORT = 41234                                                                 # the port the backend bound, made up


def window():
    """A `ShellWindow` over a fake parent and a recording opener, on `PORT`."""
    parent, opener = FakeParentLink(), FakeBrowser()                         # where each address may go
    return ShellWindow(parent, lambda: PORT, opener=opener.open_window), parent, opener


@pytest.mark.parametrize("url", [f"http://127.0.0.1:{PORT}/made-up-code", f"http://127.0.0.1:{PORT}/",
                                 f"http://127.0.0.1:{PORT}/s3cr3t/files?x=1", f"HTTP://127.0.0.1:{PORT}/c"])
def test_the_apps_own_address_goes_to_the_parent(url):
    # Catches: the app's window opened in a browser beside the shell's window, or an own link (any path) lost.
    shown, parent, opener = window()                                         # under test
    shown.open_window(url)                                                   # the backend opens its window
    assert parent.lines == [f"ADDRESS {url}"] and opener.opened == []        # one line, as given; nothing started


@pytest.mark.parametrize("url", [f"http://127.0.0.1:{PORT + 1}/", "http://127.0.0.1/", f"http://localhost:{PORT}/c",
                                 f"http://[::1]:{PORT}/c", f"https://127.0.0.1:{PORT}/c", "https://example.org/a",
                                 f"http://user@127.0.0.1:{PORT}/c"])
def test_every_other_http_address_goes_to_the_opener(url):
    # Catches: a development server clicked in the terminal (the same loopback, another port) or another name of the
    # loopback taken for the app's own page, so that the shell's window would load a foreign page.
    shown, parent, opener = window()                                         # under test
    shown.open_window(url)                                                   # a link clicked
    assert opener.opened == [url] and parent.lines == []                     # the default browser; no line


@pytest.mark.parametrize("url", ["file:///etc/passwd", "javascript:alert(1)", f"http://127.0.0.1:{PORT}/a\nb",
                                 f"http://127.0.0.1:{PORT}/a\x07", "-x", "http://"])
def test_anything_else_is_refused_as_the_browser_refuses_it(url):
    # Catches: a local file, a script address or a control character handed to the parent or to the opener.
    shown, parent, opener = window()                                         # under test
    with pytest.raises(BrowserError, match="not an http"):                   # the browser's own refusal
        shown.open_window(url)
    assert parent.lines == [] and opener.opened == []                        # nothing went anywhere


def test_the_port_is_read_when_an_address_is_opened():
    # Catches: a window built before the bind that keeps the port asked for (`APP_PORT`), not the one bound.
    port, parent, opener = [0], FakeParentLink(), FakeBrowser()              # not bound yet
    shown = ShellWindow(parent, lambda: port[0], opener=opener.open_window)  # built before the bind
    port[0] = PORT                                                           # bound now
    shown.open_window(f"http://127.0.0.1:{PORT}/c")                          # its own address
    assert parent.lines == [f"ADDRESS http://127.0.0.1:{PORT}/c"] and opener.opened == []


def test_shell_window_has_the_browsers_public_names_and_signatures_and_no_other():
    # Catches: a window the launcher's three callers cannot use as `Browser`, or one that grew a name they would
    # start to rely on (the contract test compares a fake with its adapter, never these two).
    mine, real = public_methods(ShellWindow), public_methods(Browser)        # both sides
    assert set(mine) == set(real) == {"open_window"}                         # the same names, no other
    assert all(str(inspect.signature(mine[n])) == str(inspect.signature(real[n])) for n in real)  # the same signatures


@pytest.fixture
def path_dir(tmp_path, monkeypatch):
    """A folder that is the whole PATH: only the stand-ins a test writes there can run."""
    folder = tmp_path / "bin"                                                # the stand-ins' folder
    folder.mkdir()                                                           # empty: no program at all
    monkeypatch.setenv("PATH", str(folder))                                  # restored after the test
    return folder                                                            # for the test's stand-ins


def no_reaper_left() -> bool:
    """True when every reaper thread has ended: each process was waited for."""
    return not any(t.name == spawn.REAPER_NAME and t.is_alive() for t in threading.enumerate())


def test_open_default_runs_xdg_open_with_the_address_alone_and_reaps_it(path_dir, tmp_path):
    # Catches: the reference browser's `--app` window started for an outside page, the address split or quoted, or
    # the process left a zombie.
    record = tmp_path / "record.jsonl"                                       # every call of either stand-in
    standin(path_dir, "flatpak", record=record, rules={"info": {"code": 0}})  # installed: still not used
    standin(path_dir, "xdg-open", record=record)                             # the default browser
    open_default("https://example.org/a?b=c")                                # returns at once
    assert wait_until(lambda: len(calls(record)) == 1)                       # one call
    assert [c["argv"] for c in calls(record)] == [["https://example.org/a?b=c"]]  # xdg-open alone, never flatpak
    assert wait_until(no_reaper_left)                                        # reaped


def test_open_default_without_xdg_open_is_a_typed_error(path_dir):
    # Catches: a link that opens nothing, in silence.
    with pytest.raises(BrowserError, match="xdg-open"):                      # names what is missing
        open_default("https://example.org/")


@pytest.mark.parametrize("url", ["file:///etc/passwd", "javascript:alert(1)", "https://example.org/\nsecond"])
def test_open_default_refuses_before_any_process(url, path_dir, tmp_path):
    # Catches: the opener reached with an address the window refuses.
    record = tmp_path / "record.jsonl"                                       # would hold any call
    standin(path_dir, "xdg-open", record=record)                             # present
    with pytest.raises(BrowserError, match="not an http"):                   # refused
        open_default(url)
    assert calls(record) == []                                               # nothing ran
