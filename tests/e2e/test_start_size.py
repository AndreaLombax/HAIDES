"""The start, in headless Chrome on the fake app: a session left selected opens its pty at the grid the shown widget
has, whatever order the page's frames take, and is told no other size in its first three seconds.

Each check forces one order, with a script evaluated before the page's own: the page's `resize` frames sent at once,
each held 600 ms, or all held until the check releases them; or the terminal socket's first frames (the join's
`owner`, `size`, `reset`) delivered 300 ms after the first state was drawn, so after the page's last fit. The size the
pty opened at is read from the backend's own `pty.open` line and a change from its `pty.resize` lines (`state`
`changed`), in the file the scene `log_file` writes, never from the page's report.

S1. Sent at once, held 600 ms, held until released 800 ms after the join, the join's frames after the last fit: one
    `pty.open`, at the shown widget's grid (`window.__ade.size()`), and no change in its first 3 s.
S2. The Diff tab kept: the widget has no box, so the page tells nothing; the pty opens at the bound at the size held,
    no change in its first 3 s, then ONE change, to the widget's grid, once the Session tab is shown.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_start_size.py
"""
import asyncio                                                               # the browser and the app's process
import json                                                                  # the script's settings, the log's lines
import signal                                                                # the fake app's end
import sys                                                                   # this interpreter
import time                                                                  # deadlines
from pathlib import Path                                                     # the log's file, the profile

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import Chrome, Target                                     # headless Chrome, one page
from tests.e2e.person import READY                                           # the first state drawn
from tests.e2e.test_settings import REPO                                     # the repository's root
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SESSION = ("terminal_stream", "log_file")                                    # a live row left selected, kept widths
DIFF = ("terminal_stream", "kept_tab_diff", "log_file")                      # the same, the Diff tab kept
WINDOW = (1280, 800)                                                         # the shell's window
FIRST_S = 3.0                                                                # the pty's first seconds
# the order forced: `HOLD` is "now", a number of ms, or "hold" (until `window.__release()`); `LATE` delays every
# frame of the terminal socket until 300 ms after the state socket's first frame
ORDER = """(() => {
  const HOLD = %s, LATE = %s;
  const WS = window.WebSocket;
  let late = LATE ? [] : null, handler = null, stateSeen = false;
  window.__held = [];
  function Ordered(url, protocols) {
    const ws = protocols === undefined ? new WS(url) : new WS(url, protocols);
    const route = new URL(url).pathname.split('/').pop();
    if (route === 'state') ws.addEventListener('message', () => {
      if (stateSeen || !late) return;
      stateSeen = true;
      setTimeout(() => { const queued = late; late = null; for (const e of queued) handler(e); }, 300);
    });
    if (route !== 'term') return ws;
    const send = ws.send.bind(ws);
    window.__release = () => { for (const d of window.__held.splice(0)) send(d); };
    ws.send = (d) => {
      if (typeof d !== 'string' || JSON.parse(d).type !== 'resize' || HOLD === 'now') return send(d);
      if (HOLD === 'hold') { window.__held.push(d); return undefined; }
      setTimeout(() => { if (ws.readyState === 1) send(d); }, HOLD);
      return undefined;
    };
    if (LATE) {
      Object.defineProperty(ws, 'onmessage', { get: () => handler, set: (fn) => { handler = fn; } });
      ws.addEventListener('message', (e) => { if (late) late.push(e); else if (handler) handler(e); });
    }
    return ws;
  }
  Ordered.prototype = WS.prototype;
  for (const k of ['CONNECTING', 'OPEN', 'CLOSING', 'CLOSED']) Ordered[k] = WS[k];
  window.WebSocket = Ordered;
})();"""
SIZE = "window.__ade.size()"                                                 # the shown widget's grid
TAB = ("fetch('command', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify("
       "{name: 'tab', args: {tab: 'session'}})}).then((r) => r.json()).then((a) => a.ok)")  # as the tab's click sends


async def scene_app(scenes: "tuple[str, ...]", extra: "tuple[str, ...]" = ()) -> "tuple[asyncio.subprocess.Process, str, Path]":
    """Start the fake app with `scenes` (and `extra` arguments: a layer); its address and the log's file (`EVENTS`,
    printed before the address)."""
    args = [arg for scene in scenes for arg in ("--scene", scene)] + list(extra)  # in the order given
    app = await asyncio.create_subprocess_exec(sys.executable, "-m", "tests.fakes.app", *args, cwd=str(REPO),
                                               stdout=asyncio.subprocess.PIPE)  # the scenes' fakes
    events = None                                                            # the log's file, once said
    while True:                                                              # the lines before the address
        line = (await asyncio.wait_for(app.stdout.readline(), 20)).decode()  # one line
        if line.startswith("EVENTS "):                                       # the scene `log_file`
            events = Path(line.split(" ", 1)[1].strip())                     # where each event is written
        if line.startswith("ADDRESS "):                                      # the page's address
            return app, line.split(" ", 1)[1].strip(), events                # all three


async def ordered_page(chrome: Chrome, url: str, source: str) -> Target:
    """A new page on `url` whose `source` runs before the page's own scripts (as `Chrome.new_page`, plus that)."""
    created = await chrome.browser.send("Target.createTarget", {"url": "about:blank"})  # an empty page first
    async with chrome.http.get(f"{chrome.base}/json/list") as response:      # its socket address
        listing = await response.json()                                      # every target
    ws_url = next(t["webSocketDebuggerUrl"] for t in listing if t.get("id") == created["targetId"])  # this one
    page = Target(chrome.http, ws_url, created["targetId"])                  # the page
    await page.connect()                                                     # connected
    chrome.pages.append(page)                                                # closed with Chrome
    await page.send("Page.enable")                                           # page events
    await page.send("Page.addScriptToEvaluateOnNewDocument", {"source": source})  # before the page's own
    await page.viewport(*WINDOW)                                             # the shell's window
    await page.send("Page.navigate", {"url": url})                           # the address under test
    return page                                                              # ready


async def drawn(page: Target, timeout: float = 30.0) -> bool:
    """True once the page has drawn a first state; False at the deadline (a page still loading reads nothing)."""
    end = time.monotonic() + timeout                                         # bounded
    while time.monotonic() < end:                                            # until the deadline
        try:
            if await page.eval(READY):                                       # the store holds a state
                return True                                                  # booted
        except RuntimeError:                                                 # no document yet
            pass                                                             # asked again
        await asyncio.sleep(0.1)                                             # a pause
    return False                                                             # never booted


def logged(path: Path, kind: str) -> "list[dict]":
    """Every line of `kind` the backend wrote so far, in order."""
    lines = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    return [line for line in lines if line["kind"] == kind]                  # as written


async def first(path: Path, kind: str, timeout: float = 15.0) -> dict:
    """The first line of `kind`, once written; an assertion error at the deadline."""
    end = time.monotonic() + timeout                                         # bounded
    while time.monotonic() < end:                                            # until written
        found = logged(path, kind)                                           # so far
        if found:                                                            # written
            return found[0]                                                  # the first
        await asyncio.sleep(0.05)                                            # a pause
    raise AssertionError(f"never logged: {kind}")                            # a failure, not a hang


def changes(path: Path, since: float, until_t: float) -> "list[list[int]]":
    """The sizes of the `pty.resize` lines that changed the pty, between two instants (wall ms)."""
    return [[e["cols"], e["rows"]] for e in logged(path, "pty.resize")       # each told size
            if e["state"] == "changed" and since <= e["t"] < until_t]        # a change, in the window


async def start(tmp_path, scenes, hold="now", late=False, release_after_s=None, then=None) -> dict:
    """One start with the order forced; what the log and the page say. `then(page, events, opened)` adds its own."""
    app, url, events = await scene_app(scenes)                               # the fake app
    chrome, seen = Chrome(tmp_path / "chrome-profile"), {}                   # its own profile; what was found
    try:
        await chrome.start()                                                 # headless
        page = await ordered_page(chrome, url, ORDER % (json.dumps(hold), json.dumps(late)))  # the order
        assert await drawn(page)                                             # the first state drawn
        if release_after_s is not None:                                      # the held frames
            join = await first(events, "terminal.join")                      # the page's join
            await asyncio.sleep(max(0.0, join["t"] / 1000 + release_after_s - time.time()))  # that long after it
            await page.eval("window.__release()")                            # sent now
        opened = await first(events, "pty.open")                             # the pty's own record
        await asyncio.sleep(max(0.0, opened["t"] / 1000 + FIRST_S - time.time()))  # its first seconds
        seen.update(open=[opened["cols"], opened["rows"]], shown=await page.eval(SIZE),
                    changes=changes(events, opened["t"], opened["t"] + FIRST_S * 1000),
                    opens=len(logged(events, "pty.open")), untold=len(logged(events, "terminal.size_untold")))
        if then is not None:                                                 # the case's own steps
            seen.update(await then(page, events, opened))                    # added
    finally:
        await chrome.close()                                                 # Chrome ends
        app.send_signal(signal.SIGTERM)                                      # the fake app ends
        await asyncio.wait_for(app.wait(), 15)                               # reaped
    print(f"seen: {json.dumps(seen)}")                                       # every value, before any is judged
    return seen                                                              # for the check


def opened_whole(seen: dict) -> None:
    """S1: one open, at the shown grid, no change in its first seconds."""
    assert seen["opens"] == 1, seen                                          # one pty
    assert seen["open"] == [seen["shown"]["cols"], seen["shown"]["rows"]], seen  # at the shown widget's grid
    assert seen["changes"] == [], seen                                       # no SIGWINCH on its first paint


def test_resizes_sent_at_once(tmp_path):
    # Catches: the join's `size` frame (120x36) told back as the page's own grid, the pty opened at it.
    opened_whole(asyncio.run(start(tmp_path, SESSION)))                      # S1, the plain order


def test_resizes_held_600_ms(tmp_path):
    # Catches: an attach that opens at its 400 ms rest before the page's first size arrives.
    opened_whole(asyncio.run(start(tmp_path, SESSION, hold=600)))            # S1, late reports


def test_resizes_held_until_released(tmp_path):
    # Catches: an attach that opens before any size was told, whenever it comes within the bound.
    opened_whole(asyncio.run(start(tmp_path, SESSION, hold="hold", release_after_s=0.8)))  # S1, released


def test_the_joins_frames_after_the_last_fit(tmp_path):
    # Catches: a grid a `size` frame set after the page's fit, told back as if fitted (120x36 at the open).
    seen = asyncio.run(start(tmp_path, SESSION, late=True))                  # S1, the join's frames late
    opened_whole(seen)                                                       # the widget's grid
    assert seen["open"] != [120, 36], seen                                   # never the size held before any told


def test_the_diff_tab_kept_tells_nothing_until_the_session_tab_is_shown(tmp_path):
    # Catches: a page with no box telling a grid it never fitted, an attach that waits for ever, or more than one
    # change when the widget is first shown.
    async def shown(page, events, opened) -> dict:
        """The Session tab shown: the changes after it, the widget's grid."""
        assert await page.eval(TAB)                                          # the tab's command
        await until(page, "window.__ade.state().view.tab === 'session'")     # shown
        await asyncio.sleep(1.5)                                             # fitted, told, taken
        return {"after": changes(events, opened["t"] + FIRST_S * 1000, time.time() * 1000), "widget": await page.eval(SIZE)}
    seen = asyncio.run(start(tmp_path, DIFF, then=shown))                    # S2
    assert seen["opens"] == 1 and seen["untold"] == 1 and seen["open"] == [120, 36], seen  # at the bound
    assert seen["changes"] == [], seen                                       # nothing in its first seconds
    assert seen["after"] == [[seen["widget"]["cols"], seen["widget"]["rows"]]], seen  # then one, to the widget's grid
