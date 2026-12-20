"""A click that shows a path in its folder (the person's request: Ctrl+click opens the folder holding the file, the
file selected), in headless Chrome at 1440×900 on the fake app with the scenes `mouse` and `link_reveal`: a file of
the session's checkout, a file outside it that exists, one outside that does not, and an address are typed on the
screen. A Ctrl+click on the underlined inside path, and a plain click on the underlined outside one, send
`reveal-link`; the fake file manager prints `REVEALED <absolute path>` once, the file pane does not change and no
press reaches the session. A Ctrl+click on an address is a plain click (`open-link`); a path with no underline takes
no command of the window's, and its press is the session's. A plain click on the inside path still opens the pane.
No folder is opened (the fake file manager keeps the path).

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_link_reveal.py [--shots DIR]
"""
import asyncio                                                               # the fake app's lines, bounded
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import CTRL                                               # the Ctrl modifier bit
from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome
from tests.e2e.test_edit_mode import SENT, TAKE                              # every command and its arguments
from tests.e2e.test_link_click import SEGS, rest_on                          # the underline; resting on a text
from tests.e2e.test_wheel_session import MOUSE_ASKED, RECORD, attached       # the row attached, the mouse asked
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.link_reveal import FOLDER, GONE, INSIDE, OUTSIDE     # the scene's paths

pytestmark = pytest.mark.browser                                             # collected only with --e2e
URL = "https://made-up.invalid/guide"                                        # an address: confirmed without a read
LINES_S = 1.5                                                                # how long the fake app's lines are read
TOLD = ("REVEALED ", "ADDRESS ")                                             # the fakes' lines: a folder, a window
LINKS = ("open-link", "reveal-link")                                         # the window's commands for a click
FILE = "window.__ade.state().view.file"                                      # the file pane's file, or null
REPORTS = "window.__ade.screen().split('^[[<').length - 1"                   # mouse reports echoed on the screen
BYTES = "window.__sent.filter((f) => f.startsWith('bytes:')).length"         # frames of bytes sent since the reset


async def lines(app) -> "list[str]":
    """The fake file manager's and the fake browser's lines printed within `LINES_S`, in order (the app's own
    start-up line, still unread, is left out)."""
    loop, out = asyncio.get_running_loop(), []                               # the clock; what was printed
    end = loop.time() + LINES_S                                              # the bound
    while (left := end - loop.time()) > 0:                                   # until the bound
        try:
            line = await asyncio.wait_for(app.stdout.readline(), left)       # one line, or the bound
        except asyncio.TimeoutError:                                         # nothing more in time
            break                                                            # done
        if not line:                                                         # the app's output ended
            break                                                            # done
        text = line.decode().rstrip("\n")                                    # one line
        if text.startswith(TOLD):                                            # a fake's, not the app's own words
            out.append(text)                                                 # kept
    return out


async def click(person, app, text: str, modifiers: int) -> dict:
    """Rest on `text`, then press and release on it with `modifiers`: the underline, the link commands sent, the
    fakes' lines, the file pane, the frames of bytes sent and the mouse reports the session echoed."""
    page = person.page                                                       # page 1
    _grid, at = await rest_on(person, text)                                  # the pointer on it
    segs = await until(page, SEGS, 5.0) if text != GONE else None            # its underline, when it has one
    await asyncio.sleep(1.0 if text == GONE else 0)                          # the rest's answer, for no underline
    await page.eval("(window.__sent.length = 0, window.__args.splice(0), 1)")  # counted from this click
    reports = await page.eval(REPORTS)                                       # the session's echoes before
    await (await person.front()).mouse(at[2], at[3], modifiers=modifiers)    # pressed and released on it
    printed = await lines(app)                                               # what the fake app said meanwhile
    return {"underlined": bool(segs) if text != GONE else await page.eval(SEGS),
            "sent": [a for a in await page.eval(TAKE) if a[0] in LINKS], "lines": printed,
            "file": await page.eval(FILE), "bytes": await page.eval(BYTES),
            "reports": await page.eval(REPORTS) - reports}


async def checks(person, app) -> dict:
    """Each click once, the pane's own last; every value kept for the judgement."""
    page, seen = person.page, {}                                             # the page; what was found
    await attached(person)                                                   # no press anywhere
    await until(page, MOUSE_ASKED, 20)                                       # the stand-in asked for the mouse
    await page.eval("(window.__ade.focus(), 1)")                             # the keys to the session
    await person.type(f"{INSIDE} {OUTSIDE} {GONE} {URL} ")                   # echoed as text
    await person.wait_screen(lambda s: URL in s, 10.0)                       # on the screen
    await page.eval(SENT)                                                    # every command and its arguments
    await page.eval(RECORD)                                                  # every frame the page sends
    seen["ctrl_inside"] = await click(person, app, INSIDE, CTRL)             # the folder, the file selected
    seen["plain_outside"] = await click(person, app, OUTSIDE, 0)             # outside: shown in its folder
    await person.shot("reveal-01-outside-underlined")
    seen["ctrl_outside"] = await click(person, app, OUTSIDE, CTRL)           # the same, with Ctrl
    seen["ctrl_url"] = await click(person, app, URL, CTRL)                   # an address has no folder
    seen["plain_gone"] = await click(person, app, GONE, 0)                   # no underline: the session's
    seen["ctrl_gone"] = await click(person, app, GONE, CTRL)                 # the same, with Ctrl
    seen["plain_inside"] = await click(person, app, INSIDE, 0)               # the pane, as before
    seen["plain_inside"]["file"] = await until(page, FILE, 5.0)              # once the pane opened it
    return seen


def test_a_ctrl_click_and_an_outside_click_show_the_path_in_its_folder(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("mouse", "link_reveal"), checks)     # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    shown = lambda path: [f"REVEALED {path}"]                                # the fake's one line for a path
    quiet = {"bytes": 0, "reports": 0, "file": None}                         # nothing reached the session or the pane
    # Catches: a Ctrl+click that opens the pane, shows nothing, shows twice, or whose press reaches the session.
    assert seen["ctrl_inside"] == {"underlined": True, "sent": [["reveal-link", {"text": INSIDE}]],
                                   "lines": shown(f"{FOLDER}/{INSIDE}"), **quiet}
    # Catches: an outside path that exists left without an underline, refused, or opened in the pane.
    for name in ("plain_outside", "ctrl_outside"):                           # plain and with Ctrl alike
        assert seen[name] == {"underlined": True, "sent": [["reveal-link", {"text": OUTSIDE}]],
                              "lines": shown(OUTSIDE), **quiet}, name
    # Catches: an address sent to the file manager on Ctrl+click (it has no folder).
    assert seen["ctrl_url"]["sent"] == [["open-link", {"text": URL}]] and seen["ctrl_url"]["lines"] == [f"ADDRESS {URL}"]
    # Catches: an outside path that is not there underlined, or its click taken from the session.
    for name in ("plain_gone", "ctrl_gone"):                                 # no underline either way
        assert seen[name]["underlined"] is None and seen[name]["sent"] == [] and seen[name]["lines"] == [], name
        assert seen[name]["reports"] >= 1, name                              # the press reached the session
    # Catches: the plain click on an inside path no longer opening the pane, or showing the folder instead.
    assert seen["plain_inside"]["sent"] == [["open-link", {"text": INSIDE}]] and seen["plain_inside"]["lines"] == []
    assert seen["plain_inside"]["file"] == INSIDE
