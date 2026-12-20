"""The reopen, in headless Chrome on the fake app (the default fixture's `cat -v` rows, the scenes `shell` and `log_file`, the
test-only layer `layer_close`): every socket of the page closed from the server's side, then the fake app stopped.

C1. The layer closes every page socket (code 4000) while the backend runs on: every socket of the page opens again
    within 2 s, and the page says nothing meanwhile (no line, no banner); the pty opens again, at the page's grid
    (`window.__ade.size()`, read against the backend's `pty.open`); a key typed after it reaches the pty (`cat -v`
    echoes it on the session's screen); the drawer's shell answers again (`window.__ade.shellScreen`); the backend
    logged one `page_socket.closed` per socket, each with its route and the code the close ended with (the page's
    answer to the server's 4000: Chrome answers 1000). A first size of the reopened page
    refused (a dead owner: the old socket's close not yet seen) is recorded, never a failure.
C2. The fake app stopped: nothing before 2 s, the quiet line from 2 s, no banner at 5 s and at 25 s, the banner after
    30 s (the one check that waits the real 30 s). The line and the banner are tested as there or not, never by
    their words; both start under the top bar, and the bar dims with the rest under the banner only.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_reconnect.py
"""
import asyncio                                                               # the browser and the app's process
import json                                                                  # every value, printed
import signal                                                                # the layer's signal, the app's end
import time                                                                  # instants

import pytest                                                                # the `browser` marker

from tests.e2e.person import AutoPerson                                      # headless Chrome on the page
from tests.e2e.shell_page import IN_TERM, attached, has, toggled, typed      # the drawer's helpers
from tests.e2e.test_review_page import reload_recording_sockets             # the page again, its sockets kept
from tests.e2e.test_start_size import first, logged, scene_app               # the fake app and its log
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.layer_close import SIGNAL                                   # the server's close, asked

pytestmark = pytest.mark.browser                                             # collected only with --e2e
LAYER = ("--layer", "tests.fakes.layer_close")                               # the server's close, on a signal
ROW = "00000002"                                                             # a running row of the default fixture
LIVE = "(t => t.kind === 'attach' && t.alive && !t.card)(window.__ade.state().terminal)"  # a pty shown
# each route's newest socket made after the first `n`: all open → the routes, else false
REOPENED = """(n => { const newest = {};
  window.__sockets.slice(n).forEach((s) => { const u = new URL(s.url); newest[u.pathname.split('/').pop() + u.search] = s; });
  const routes = Object.keys(newest), old = new Set(window.__sockets.slice(0, n).map((s) => {
    const u = new URL(s.url); return u.pathname.split('/').pop() + u.search; }));
  return [...old].every((r) => newest[r] && newest[r].readyState === 1) && routes.sort(); })(%d)"""
SAYS = ("(() => { const bar = document.getElementById('topbar'), said = getComputedStyle(document.body, '::before');"
        "return {link: document.documentElement.dataset.link || null, drawn: said.content !== 'none',"
        "under: parseFloat(said.top) >= bar.getBoundingClientRect().bottom,"
        "bar: getComputedStyle(bar).opacity}; })()")                       # what the page shows, where, the bar's dim


async def says(page) -> dict:
    """The page's state now: `link` ("reconnecting", "stopped" or None), whether anything is drawn for it, whether
    that starts under the top bar, and the bar's opacity."""
    return await page.eval(SAYS)                                             # plain values


async def server_close(person, app, events) -> dict:
    """C1: the layer's close, the reopen, the pty again, a key, the drawer."""
    page, seen = person.page, {}                                             # the page; what was found
    n = await page.eval("window.__sockets.length")                           # the sockets so far
    grid = await page.eval("window.__ade.size()")                            # the page's grid
    opens = len(logged(events, "pty.open"))                                  # the ptys so far
    at = time.time() * 1000                                                  # the close's instant (wall ms)
    app.send_signal(SIGNAL)                                                  # every page socket closed by the server
    samples, routes, end = [], None, time.monotonic() + 2.0                  # what the page said; the routes back
    while time.monotonic() < end:                                            # 2 s at most
        samples.append(await says(page))                                     # nothing, expected
        routes = routes or await page.eval(REOPENED % n)                     # every route back, once
        await asyncio.sleep(0.1)                                             # a pause
    seen.update(routes=routes, said=[s for s in samples if s["link"] or s["drawn"]], grid=grid)
    await until(page, LIVE, 10.0)                                            # the pty shown again
    reopened = [e for e in logged(events, "pty.open")][opens:]               # the ptys made after the close
    seen["opened"] = [[e["cols"], e["rows"]] for e in reopened]              # their sizes
    seen["closed"] = sorted((e["name"], e["code"]) for e in logged(events, "page_socket.closed") if e["t"] >= at)
    seen["refused"] = [e for e in logged(events, "terminal.resize") if e["t"] >= at and e["state"] == "refused"]
    await page.eval("window.__ade.focus()")                                  # the keys to the session
    await until(page, IN_TERM)                                               # there
    await person.type("made up after the reopen")                            # a person's keys
    seen["typed"] = bool(await until(page, "window.__ade.screen().includes('made up after the reopen')", 10.0))
    await page.eval("document.querySelector('#shell textarea').focus()")     # the keys to the drawer's shell
    await typed(person, "again")                                             # a person's keys
    seen["shell"] = bool(await until(page, has("again"), 10.0))              # echoed by its `cat -v`
    return seen                                                              # for the assertions


async def backend_stopped(person, app) -> dict:
    """C2: the fake app ends; what the page says at 1, 2.5, 5, 25 and 31 s."""
    page, seen = person.page, {}                                             # the page; what was found
    app.send_signal(signal.SIGTERM)                                          # the backend ends
    start = time.monotonic()                                                 # from its end
    for at in (1.0, 2.5, 5.0, 25.0, 31.0):                                   # the instants
        await asyncio.sleep(max(0.0, start + at - time.monotonic()))         # that long after
        seen[str(at)] = await says(page)                                     # what is shown
    return seen                                                              # for the assertions


def test_every_socket_reopens_by_itself_and_the_page_says_so_only_after_2_s(tmp_path):
    """Every value read once, then judged."""
    async def body() -> dict:
        app, url, events = await scene_app(("shell", "log_file"), LAYER)     # the default rows, the layer
        person = AutoPerson(url, tmp_path / "evidence", tmp_path / "chrome-profile")  # headless, its own profile
        try:
            await person.start()                                             # Chrome, then the page
            assert await person.wait_ready()                                 # the first state drawn
            await reload_recording_sockets(person.page)                      # its sockets kept
            await attached(person, ROW)                                      # 1440x900, the row attached
            await first(events, "pty.open")                                  # its pty
            await toggled(person, True)                                      # the drawer, a shell running
            await typed(person, "first")                                     # its keys
            await until(person.page, has("first"))                           # echoed
            seen = {"close": await server_close(person, app, events)}        # C1
            seen["stop"] = await backend_stopped(person, app)                # C2
            return seen                                                      # every value
        finally:
            await person.stop()                                              # Chrome ends
            if app.returncode is None:                                       # still running (a check failed early)
                app.send_signal(signal.SIGTERM)                              # ended
            await asyncio.wait_for(app.wait(), 15)                           # reaped
    seen = asyncio.run(body())                                               # one run
    print(f"seen: {json.dumps(seen)}")                                       # every value, before any is judged
    close, stop = seen["close"], seen["stop"]                                # the two parts
    # Catches: a socket that stays closed (the page dead until a reload), or one that took more than 2 s.
    assert close["routes"] and {"state", "term", "shell-tab"} <= {r.split("?")[0] for r in close["routes"]}, close
    # Catches: a line or a banner drawn for a close the page recovers from at once.
    assert close["said"] == [], close["said"]
    # Catches: no pty after the reopen, or one opened at another size than the page's grid.
    assert close["opened"][:1] == [[close["grid"]["cols"], close["grid"]["rows"]]], close
    # Catches: keys or a shell that no longer reach their pty after the reopen.
    assert close["typed"] is True and close["shell"] is True, close
    # Catches: a close the backend does not say, or said without its route or its code.
    assert {name for name, _ in close["closed"]} >= {"state", "term", "shell", "shell-tab"}, close["closed"]
    assert all(isinstance(code, int) for _, code in close["closed"]), close["closed"]  # the code the close ended with
    # Catches: a page that speaks before 2 s, no quiet line, a banner before 30 s, or none after; either over the
    # top bar, or a bar left bright under the banner.
    assert not stop["1.0"]["link"] and not stop["1.0"]["drawn"], stop
    assert stop["2.5"] == {"link": "reconnecting", "drawn": True, "under": True, "bar": "1"}, stop
    assert stop["5.0"]["link"] == "reconnecting" and stop["25.0"]["link"] == "reconnecting", stop
    assert stop["31.0"] == {"link": "stopped", "drawn": True, "under": True, "bar": "0.45"}, stop
