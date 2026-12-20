"""Contract of `adapters.browser`: `flatpak` and `xdg-open` are stand-ins in a folder that is the whole PATH, so no
browser window can open; each call is recorded. The browser is never waited for, yet always reaped."""
import threading                                                             # the reapers

import pytest                                                                # parametrised refusals

from ade.adapters import spawn                                               # the reapers' name
from ade.adapters.browser import Browser, BrowserError                       # under test
from tests.contract.standins import calls, standin, wait_until               # stand-in programs
from tests.fakes.browser import FakeBrowser                                  # the same refusals

URL = "http://127.0.0.1:1/made-up-code"                                     # a made-up one-time address


def no_reaper_left() -> bool:
    """True when every reaper thread has ended: each browser process was waited for."""
    return not any(t.name == spawn.REAPER_NAME and t.is_alive() for t in threading.enumerate())


@pytest.fixture
def path_dir(tmp_path, monkeypatch):
    """A folder that is the whole PATH: only the stand-ins a test writes there can run."""
    folder = tmp_path / "bin"                                                # the stand-ins' folder
    folder.mkdir()                                                           # empty: no program at all
    monkeypatch.setenv("PATH", str(folder))                                  # restored after the test
    return folder                                                            # for the test's stand-ins


def test_reference_browser_opens_an_app_window(path_dir, tmp_path):
    """With the Flatpak installed, the line is `flatpak run com.google.Chrome --app=<url>`, and nothing else
    runs. Would catch: a tab instead of an app window, the url split or quoted, or the default browser used."""
    record = tmp_path / "record.jsonl"                                       # every call of either stand-in
    standin(path_dir, "flatpak", record=record, rules={"info": {"code": 0}})  # installed
    standin(path_dir, "xdg-open", record=record)                             # must not be used
    Browser().open_window(URL)                                               # returns at once
    assert wait_until(lambda: len(calls(record)) == 2)                       # the check, then the window
    assert [c["argv"] for c in calls(record)] == [["info", "com.google.Chrome"],
                                                  ["run", "com.google.Chrome", f"--app={URL}"]]
    assert wait_until(no_reaper_left)                                        # the process was reaped


@pytest.mark.parametrize("flatpak", ["absent", "app not installed"])
def test_default_browser_when_the_reference_one_is_missing(flatpak, path_dir, tmp_path):
    """No `flatpak`, or a `flatpak` without the app: `xdg-open <url>`. Would catch: a silent failure where the
    window never appears because Chrome is not there."""
    record = tmp_path / "record.jsonl"                                       # every call
    if flatpak != "absent":                                                  # flatpak says «not installed»
        standin(path_dir, "flatpak", record=record, rules={"info": {"code": 1, "stderr": "not installed"}})
    standin(path_dir, "xdg-open", record=record)                             # the default browser
    Browser().open_window(URL)                                               # returns at once
    assert wait_until(lambda: [URL] in [c["argv"] for c in calls(record)])   # the default browser got the url
    assert ["run", "com.google.Chrome", f"--app={URL}"] not in [c["argv"] for c in calls(record)]
    assert wait_until(no_reaper_left)                                        # reaped


def test_no_browser_at_all_is_a_typed_error(path_dir):
    """Neither program: `BrowserError`, never a silent nothing. Would catch: the launcher printing nothing while
    no window opened."""
    with pytest.raises(BrowserError, match="xdg-open"):                      # names what is missing
        Browser().open_window(URL)


@pytest.mark.parametrize("url", ["file:///etc/passwd", "javascript:alert(1)", "-x", "http://", "http://a b",
                                 "https://example.org/\nsecond"])
@pytest.mark.parametrize("which", ["real", "fake"])
def test_only_http_addresses_are_opened(which, url, path_dir, tmp_path):
    """Anything but an `http(s)` address with a host is refused before a process starts, by both sides.
    Would catch: a local file or a script address handed to the browser, or a fake that accepts them."""
    record = tmp_path / "record.jsonl"                                       # would hold any call
    standin(path_dir, "flatpak", record=record, rules={"info": {"code": 0}})  # present
    standin(path_dir, "xdg-open", record=record)                             # present
    target = Browser() if which == "real" else FakeBrowser()                 # either side
    with pytest.raises(BrowserError, match="not an http"):                   # refused
        target.open_window(url)
    assert calls(record) == [] and (which == "real" or target.opened == [])  # nothing ran, nothing kept


PATH_CHROMES = ("google-chrome", "chromium", "chromium-browser")             # the order on the PATH, written out


def recorded_standins(path_dir, tmp_path, names: "tuple[str, ...]") -> dict:
    """A recording stand-in for each of `names`, each with a record of its own: name → its record."""
    records = {name: tmp_path / f"{name}.jsonl" for name in names}           # one record each: who was started
    for name, record in records.items():                                     # each stand-in
        standin(path_dir, name, record=record)                               # exits 0, records its argv
    return records                                                           # for the assertions


@pytest.mark.parametrize("name", PATH_CHROMES)
def test_each_chrome_on_the_path_alone_opens_an_app_window(name, path_dir, tmp_path):
    """No Flatpak, one Chrome name on the PATH and the default browser: that name gets `--app=<url>`, one
    argument, and the default browser is not used. Would catch: a name never tried, a tab instead of an app
    window, the url split, or the default browser chosen while a Chrome is there."""
    records = recorded_standins(path_dir, tmp_path, (name, "xdg-open"))      # the others raise OSError: absent
    Browser().open_window(URL)                                               # returns at once
    assert wait_until(lambda: calls(records[name]) != [])                    # that name was started
    assert [c["argv"] for c in calls(records[name])] == [[f"--app={URL}"]]   # once, app mode, one argument
    assert calls(records["xdg-open"]) == []                                  # the default browser left alone
    assert wait_until(no_reaper_left)                                        # reaped


def test_the_names_are_tried_in_order_and_a_name_that_cannot_start_passes_to_the_next(path_dir, tmp_path):
    """`google-chrome` there but not executable (`PermissionError`, an `OSError`), `chromium` and
    `chromium-browser` both there: `chromium` alone is started. Would catch: a stop at the first name that
    exists, an order that is not the list's, or an error other than «absent» taken as the end."""
    (path_dir / "google-chrome").write_text("#!/bin/sh\n", encoding="utf-8")  # there, mode 0644: cannot be run
    records = recorded_standins(path_dir, tmp_path, ("chromium", "chromium-browser", "xdg-open"))
    Browser().open_window(URL)                                               # returns at once
    assert wait_until(lambda: calls(records["chromium"]) != [])              # the second name started
    assert [c["argv"] for c in calls(records["chromium"])] == [[f"--app={URL}"]]  # app mode, once
    assert calls(records["chromium-browser"]) == [] and calls(records["xdg-open"]) == []  # nothing after it
    assert wait_until(no_reaper_left)                                        # reaped


def test_the_flatpak_comes_before_every_name_on_the_path(path_dir, tmp_path):
    """The Flatpak installed and all three names there: only the Flatpak's line runs. Would catch: a name on the
    PATH preferred to the reference browser, or both started."""
    record = tmp_path / "flatpak.jsonl"                                      # the Flatpak's calls
    standin(path_dir, "flatpak", record=record, rules={"info": {"code": 0}})  # installed
    records = recorded_standins(path_dir, tmp_path, (*PATH_CHROMES, "xdg-open"))  # all there, none to be used
    Browser().open_window(URL)                                               # returns at once
    assert wait_until(lambda: len(calls(record)) == 2)                       # the check, then the window
    assert [c["argv"] for c in calls(record)] == [["info", "com.google.Chrome"],
                                                  ["run", "com.google.Chrome", f"--app={URL}"]]
    assert all(calls(r) == [] for r in records.values())                     # no other browser started
    assert wait_until(no_reaper_left)                                        # reaped


def test_with_no_chrome_anywhere_the_default_browser_opens(path_dir, tmp_path):
    """The Flatpak without the app and none of the three names: `xdg-open <url>` alone. Would catch: the list's
    end taken as «no browser» while the default one is there."""
    standin(path_dir, "flatpak", rules={"info": {"code": 1, "stderr": "not installed"}})  # no app
    records = recorded_standins(path_dir, tmp_path, ("xdg-open",))           # the default browser only
    Browser().open_window(URL)                                               # returns at once
    assert wait_until(lambda: calls(records["xdg-open"]) != [])              # it got the url
    assert [c["argv"] for c in calls(records["xdg-open"])] == [[URL]]        # once, the url alone
    assert wait_until(no_reaper_left)                                        # reaped


@pytest.mark.parametrize("url", ["file:///etc/passwd", "-x", "http://a b"])
def test_a_refused_address_starts_no_chrome_on_the_path(url, path_dir, tmp_path):
    """Every browser there and an address that is not `http(s)`: refused, and no process of any of them starts.
    Would catch: the address checked only on the Flatpak's or the default browser's way."""
    records = recorded_standins(path_dir, tmp_path, (*PATH_CHROMES, "xdg-open"))  # all there
    with pytest.raises(BrowserError, match="not an http"):                   # refused
        Browser().open_window(url)
    assert all(calls(r) == [] for r in records.values())                     # nothing ran


def test_fake_browser_keeps_addresses_and_can_be_missing():
    """The fake keeps what it was asked, and stands for a machine with no browser when told.
    Would catch: a test unable to see the missing-browser error path."""
    fake = FakeBrowser()                                                     # opens nothing
    fake.open_window(URL)                                                    # kept
    fake.unavailable = True                                                  # no browser now
    with pytest.raises(BrowserError):                                        # the real adapter's error
        fake.open_window(URL)
    assert fake.opened == [URL]                                              # only the first
