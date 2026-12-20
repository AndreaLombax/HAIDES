"""The marks of `#marks` in headless Chrome: the keys switch's mark appears with its end when the person
switches it on and goes at its end; the notice of an outside command posted to the control endpoint appears with its
caller and goes at the person's next press; silent, the region takes no room in the line over the session (a
mark stands in that one line, centred, with no line of its own: the line's runs under it). It starts no
session.

The backend is served in process over the fakes, with a clock that stands still (the switch's hour passes at once);
its control route is the real application's (`build_app` carries it).

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_marks.py [--shots DIR]
"""
import asyncio                                                               # the browser and the server
from pathlib import Path                                                     # the evidence

import aiohttp                                                               # the caller's one request
import pytest                                                                # the `browser` marker

from aiohttp.test_utils import TestServer                                    # aiohttp's own in-process server
from ade import launcher                                                     # the real composition
from ade.api.access import new_code                                          # the window's one-time code
from tests.e2e.person import AutoPerson                                      # headless Chrome on the page
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.app import fake_adapters                                    # the fakes

pytestmark = pytest.mark.browser                                             # collected only with --e2e
HOME = Path("/home/user")                                                    # the fixtures' made-up home
MARKS = ("(() => { const m = document.getElementById('marks'); const r = m.getBoundingClientRect(); "
         "const t = document.getElementById('tabs').getBoundingClientRect(); const c = getComputedStyle(m); "
         "return {shown: c.display !== 'none', text: m.innerText.replace(/\\s+/g, ' ').trim(), y: r.top - t.top, "
         "h: r.height, tabs: t.height, bottom: c.borderBottomWidth, boxes: [...m.querySelectorAll('.mark-box')]"
         ".map((b) => [b.textContent, getComputedStyle(b).backgroundColor, getComputedStyle(b).color])}; })()")
ROLE = ("((name) => { const d = document.createElement('div'); d.style.color = `var(--${name})`; document.body.append(d); "
        "const c = getComputedStyle(d).color; d.remove(); return c; })")     # a role variable as the page draws it
SWITCH_ON = ("fetch('command', {method: 'POST', headers: {'Content-Type': 'application/json'}, "
             "body: JSON.stringify({name: 'keys-switch', args: {on: true}})}).then((r) => r.json())")  # the settings row's


async def served(root: Path):
    """The backend over the fakes, started as `launcher.start` starts it (no poll on the clock), served on a free
    loopback port with its control route; (backend, server)."""
    backend = launcher.build(fake_adapters(root, home=HOME))                 # the real wiring, a clock that stands still
    server = TestServer(backend.app, host="127.0.0.1")                       # a free port
    await server.start_server()                                              # serving
    backend.access.port = server.port                                        # the Host check can pass
    backend.settings.load()                                                  # the palette's variables
    backend.hub.restore(start="session_alone")                               # the home view
    await backend.sessions.poll_once()                                       # the fixture's three rows
    return backend, server                                                   # ready for a window


async def post(backend, command: str, args: dict, caller: "str | None") -> dict:
    """One outside command, as `ade` sends it."""
    async with aiohttp.ClientSession() as http:                              # a client of its own
        response = await http.post(f"http://127.0.0.1:{backend.access.port}/control", json={
            "command": command, "args": args, "caller": caller},
            headers={"Authorization": f"Bearer {backend.access.token}"})     # the control token
        return await response.json()                                         # the table's answer


async def marks_checks(person, backend) -> dict:
    """Silent; the switch on and at its end; a caller's command and the person's press; what was seen."""
    seen, page = {}, person.page                                             # what was found; the page
    await page.viewport(1440, 900)                                           # the drawn window's size
    await page.send("Emulation.setTimezoneOverride", {"timezoneId": "UTC"})  # `hh:mm` as this test writes it
    seen["roles"] = {r: await page.eval(f"{ROLE}({r!r})") for r in ("ground", "orange", "yellow", "purple")}
    seen["silent"] = await page.eval(MARKS)                                  # nothing to say yet
    seen["switched"] = await page.eval(SWITCH_ON)                            # the person's switch
    seen["keys"] = await until(page, f"(() => {{ const m = {MARKS}; return m.text && m; }})()")  # its mark
    await person.shot("marks-01-keys-on")
    await backend.adapters.clock.advance(3600.0)                             # the hour passes
    seen["ended"] = await until(page, f"(() => {{ const m = {MARKS}; return !m.shown && m; }})()")  # gone
    seen["by_script"] = await post(backend, "tab", {"tab": "session"}, None)  # a script's command
    seen["notice"] = await until(page, f"(() => {{ const m = {MARKS}; return m.text && m; }})()")
    await post(backend, "state", {}, "00000000-0000-4000-8000-000000000002")  # a listed session's read
    await page.eval(SWITCH_ON)                                               # and the switch on again
    seen["both"] = await until(page, f"(() => {{ const m = {MARKS}; return m.boxes.length === 2 && "
                                     "m.text.includes('made-up') && m; })()")
    await person.shot("marks-02-keys-and-outside")
    await person.key("x")                                                    # the person presses a key
    seen["pressed"] = await until(page, f"(() => {{ const m = {MARKS}; return m.boxes.length === 1 && m; }})()")
    await person.shot("marks-03-after-a-press")
    return seen                                                              # for the assertions


def test_marks_appear_and_end(tmp_path, request):
    # Catches: a switch that runs with no mark (the person cannot see that callers may type), a mark that outlives the
    # switch, an outside command with no notice or with the wrong caller, a notice that survives the person's press,
    # and a silent region that still takes room in the tab row.
    shots = request.config.getoption("--shots")                              # a person's folder, or the test's
    evidence = Path(shots).resolve() if shots else tmp_path / "evidence"     # where the screenshots land

    async def body():
        backend, server = await served(tmp_path / "app")                     # in process
        code = new_code(backend.access, backend.adapters.clock.monotonic())  # the window's address
        person = AutoPerson(f"http://127.0.0.1:{server.port}/{code}", evidence, tmp_path / "chrome-profile")
        try:
            await person.start()                                             # Chrome, then the page on the code
            assert await person.wait_ready()                                 # the first state drawn
            return await marks_checks(person, backend)                       # the checks
        finally:
            await person.stop()                                              # Chrome ends
            await server.close()                                             # the server ends
    seen = asyncio.run(body())                                               # one run
    roles = seen["roles"]                                                    # the palette's colours
    assert seen["silent"]["shown"] is False and seen["silent"]["text"] == ""  # no room, no words
    assert seen["switched"] == {"ok": True, "result": {"keys_on": True, "keys_until": 1_800_003_600.0, "outside": None}}
    keys = seen["keys"]                                                      # the switch's mark
    assert keys["text"] == "remote typing on until 09:00"                    # 08:00 UTC on the fake clock, plus an hour
    assert keys["boxes"] == [["on until 09:00", roles["orange"], roles["ground"]]]  # orange box, ground ink
    assert abs(keys["y"] + keys["h"] / 2 - keys["tabs"] / 2) <= 1 and round(keys["tabs"]) == 40  # centred in the line
    assert keys["bottom"] == "0px"                                           # no line of its own (no tab box)
    assert seen["ended"]["text"] == ""                                       # gone at its end
    assert seen["by_script"]["ok"] is True                                   # the caller's command ran
    assert seen["notice"]["text"] == "outside tab from a script"             # what, and who
    assert seen["notice"]["boxes"] == [["tab", roles["yellow"], roles["ground"]]]  # a warning's box
    assert seen["both"]["text"] == "remote typing on until 10:00 outside state from made-up text 2"  # on again an hour later
    assert seen["pressed"]["text"] == "remote typing on until 10:00"         # the press took the notice away
    assert len(list(evidence.glob("*-marks-*.png"))) == 3                    # a screenshot of each
