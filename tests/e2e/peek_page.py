"""What the edge peek's browser checks share: the fake app with the scene `whole` (every wing hidden as
it starts) in headless Chrome at 1440x900, the guide's row selected and attached; the centre's boxes and the
terminal's size as the page draws them; the pointer moved with the browser's own events (`Input.dispatchMouseEvent`,
`mouseMoved`); a peek waited for (bounded at 10 s) and «nothing opens» looked at again after one second.

No check gates on a time a loaded machine can miss: a check waits until something shows; a crossing that must open
nothing reads from the page's own listener how long the pointer was seen in the zone, and is tried again when the
machine made it as long as a rest.
"""
from __future__ import annotations

import asyncio                                                               # pauses
import contextlib                                                            # the app and the browser, ended
import json                                                                  # values written into page scripts
import signal                                                                # the fake app's end
from pathlib import Path                                                     # the test's folder

from tests.e2e.pane_page import SENT, command                                # every command sent; a page's command
from tests.e2e.person import AutoPerson                                      # headless Chrome on the page
from tests.e2e.test_settings import scene_app                                # the fake app with scenes
from tests.e2e.test_window import until                                      # a page condition

REGIONS = {"left": "bar", "bottom": "keymenu", "right": "filepane"}       # edge → region id (no top region)
CENTRE = """(() => { const b = (id) => { const r = document.getElementById(id).getBoundingClientRect();
  return [r.left, r.top, r.width, r.height]; }; return {pane: b('pane'), term: b('term'), size: window.__ade.size()}; })()"""
PEEKED = """(id => { const e = document.getElementById(id);
  return e.classList.contains('peek') && getComputedStyle(e).display !== 'none' && getComputedStyle(e).position === 'fixed'; })"""
ANY_PEEK = "[...document.querySelectorAll('.peek')].map((e) => e.id)"        # every region carrying the class
FOCUS = """(() => { const a = document.activeElement; return a ? (a.id || a.className || a.tagName) : null; })()"""
ZONE_WATCH = """(() => { window.__zone = []; const rec = (e) => window.__zone.push({t: e.timeStamp, type: e.type,
  x: e.clientX, y: e.clientY, out: e.type === 'mouseout' && e.relatedTarget === null});
  window.addEventListener('pointermove', rec, true); document.addEventListener('mouseout', rec, true); return 1; })()"""
GUIDE_ROW = 2                                                                # «write the api guide», as the look selects


@contextlib.asynccontextmanager
async def window(tmp_path: Path, *scenes: str):
    """The fake app with `scenes` (`whole` by default) and one page at 1440x900, drawn; both ended after."""
    app, url = await scene_app(*(scenes or ("whole",)))                      # the scenes' fakes
    person = AutoPerson(url, tmp_path / "evidence", tmp_path / "chrome-profile")  # headless, its own profile
    try:
        await person.start()                                                 # Chrome, then the page on the code
        assert await person.wait_ready()                                     # the first state drawn
        await person.page.viewport(1440, 900)                                # the drawn window's size
        await person.front()                                                 # drawn frames
        yield person                                                         # the checks
    finally:
        await person.stop()                                                  # Chrome ends
        app.send_signal(signal.SIGTERM)                                      # the fake app ends, by its own pid
        await asyncio.wait_for(app.wait(), 10)                               # reaped


async def attach_guide(page) -> str:
    """Select the guide's row as a click does (`select … now`), every wing still hidden; wait until its terminal is
    attached and drawn with no card. The row's key."""
    key = await page.eval(f"window.__ade.state().rows[{GUIDE_ROW}].key")    # the guide's row
    await command(page, "select", {"session": key, "now": True})             # a click's command
    await until(page, f"(() => {{ const t = window.__ade.state().terminal; return t.kind === 'attach' && t.alive "
                      f"&& t.session === {json.dumps(key)} && !t.card; }})()")  # attached, the loader gone
    await until(page, "getComputedStyle(document.getElementById('term')).display !== 'none' "
                      "&& window.__ade.size().cols > 0")                     # the widget drawn and sized
    await asyncio.sleep(0.5)                                                 # the size told to the pty settles
    return key                                                               # for the checks


async def centre(page) -> dict:
    """The boxes of `#pane` and `#term` and the terminal's size, as drawn now."""
    return await page.eval(CENTRE)                                           # plain values


async def record_sent(page) -> None:
    """From now on, every command the page sends is recorded in `window.__sent` (emptied)."""
    await page.eval(SENT)                                                    # the wrapper, once
    await page.eval("(() => { window.__sent.length = 0; return 1; })()")      # nothing yet


async def move(page, x: float, y: float, buttons: int = 0) -> None:
    """One `mouseMoved` of the browser's own to (x, y), with `buttons` held (1: the main one)."""
    params = {"type": "mouseMoved", "x": x, "y": y}                          # a plain move
    if buttons:                                                              # a drag
        params.update(button="left", buttons=buttons)                        # the main button held
    await page.send("Input.dispatchMouseEvent", params)                      # dispatched by the browser


async def peeked(page, side: str, timeout: float = 10.0) -> bool:
    """Wait until the edge's region is shown as a peek (bounded); True, or an assertion error at the deadline."""
    return await until(page, f"{PEEKED}({json.dumps(REGIONS[side])})", timeout)  # the class, displayed, out of flow


async def settled(page, side: str) -> int:
    """Wait, in the page, until the edge's region has ended its slide (a peek comes in from outside its edge in
    150 ms); a box read before that is a box under way."""
    rid = json.dumps(REGIONS[side])                                          # its id
    return await page.eval(f"Promise.all(document.getElementById({rid}).getAnimations().map((a) => a.finished))"
                           ".then(() => 1, () => 1)")                        # every slide of it ended (or cut short)


async def gone(page, side: str, timeout: float = 10.0) -> bool:
    """Wait until the edge's region no longer carries the peek's class and is not displayed (bounded)."""
    rid = json.dumps(REGIONS[side])                                          # its id
    return await until(page, f"(() => {{ const e = document.getElementById({rid}); return !e.classList.contains('peek') "
                             "&& getComputedStyle(e).display === 'none'; })()", timeout)


async def none_after_a_second(page) -> list:
    """Look again one second later: the regions carrying the peek's class then (none expected)."""
    await asyncio.sleep(1.0)                                                 # longer than a rest
    return await page.eval(ANY_PEEK)                                         # every peeked region


async def focus(page) -> str:
    """What holds the keyboard focus, by its id or class."""
    return await page.eval(FOCUS)                                            # plain


async def watch_zone(page) -> None:
    """Record every pointer move and every exit from the window the page hears, with the page's own time."""
    await page.eval(ZONE_WATCH)                                              # in the page


async def time_in_zone(page, inside) -> float:
    """How long the page saw the pointer in the zone during the last moves: from the first recorded move that
    `inside` accepts to the next move or exit that leaves it, in ms."""
    events = await page.eval("window.__zone.splice(0)")                      # taken, and emptied
    start = None                                                             # the first move into the zone
    for e in events:                                                         # in order
        if start is None and e["type"] == "pointermove" and inside(e["x"], e["y"]):  # into the zone
            start = e["t"]                                                   # from here
        elif start is not None and (e["out"] or (e["type"] == "pointermove" and not inside(e["x"], e["y"]))):
            return e["t"] - start                                            # left it
    return float("inf") if start is not None else 0.0                        # never left, or never in
