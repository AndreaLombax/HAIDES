"""One rule for the panels, and Esc, on the fake
app with the scene `whole` in headless Chrome at 1440×900. With each of the three panels open (new session, settings,
help): a click on another row, a click on a tree file, the fold control, the `tab` key and ↵ from the bar close it
and do what they ask; Esc after a click beside the panel's column, on its title in the line over the session
and on the bar closes it; the
focus after a row click and a tree-file click is where the same click leaves it with no panel; Ctrl+Q inside a panel
closes it and sends one `unfold`. Folded, with the focus outside the terminal, Esc brings back what the fold hid, or
both wings. Guards: folded with the focus in the terminal, Esc reaches the session and
the window stays folded; shown, Esc changes nothing; a `select` through the control route leaves a panel open.
No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_panels_rule.py [--shots DIR]
"""
import asyncio                                                               # the quiet period passes
import json                                                                  # values written into page scripts
import signal                                                                # the fake app's end
import sys                                                                   # this interpreter
from pathlib import Path                                                     # the control file, the evidence

import aiohttp                                                               # the control route, as `ade` posts
import pytest                                                                # the `browser` marker

from tests.e2e.cdp import CTRL                                               # modifier bits
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.person import AutoPerson                                      # headless Chrome on the page
from tests.e2e.test_settings import REPO, click                              # the repository; a real click
from tests.e2e.test_window import click_row, until                           # a row's click; a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
GUIDE, SHOP = "0000000d", "0000000a"                                         # row 3 (a tree), row 1
PANELS = ("new", "settings", "help")                                         # the three panels
OPEN = "(!document.getElementById('panel').hidden && (document.getElementById('pane').dataset.panel || null))"
CLOSED = "(document.getElementById('panel').hidden && !document.getElementById('pane').dataset.panel)"
ACTIVE = "(e => e.id || e.className || e.tagName)(document.activeElement)"   # where the focus is
IN_TERM = "document.getElementById('term').contains(document.activeElement)"  # the focus in the terminal
VIEW = "window.__ade.state().view"                                           # the shared view
COMMAND = ("fetch('command', {{method: 'POST', headers: {{'Content-Type': 'application/json'}}, "
           "body: JSON.stringify({{name: {!r}, args: {}}})}}).then((r) => r.json())")  # what a click would send
SENT = """(() => { if (!window.__sent) { window.__sent = []; const f = window.fetch;
  window.fetch = (url, opts) => { try { const b = JSON.parse((opts && opts.body) || 'null'); if (b && b.name)
  window.__sent.push(b.name); } catch (e) {} return f(url, opts); }; } return 1; })()"""  # every command sent
CENTRE_OF = ("(() => {{ const e = document.querySelector({!r}); if (!e) return null; const r = e.getBoundingClientRect();"
             " return [r.left + r.width / 2, r.top + r.height / 2]; }})()")  # an element's middle
OWN_FOCUS = "(e => (e && e.focus(), !!e))(document.querySelector('#panel textarea, #panel [tabindex]'))"


async def command(page, name: str, args: str = "{}") -> dict:
    """One command from the page, as a click would send it (no panel is involved)."""
    return await page.eval(COMMAND.format(name, args))                       # its answer


async def open_panel(person, name: str) -> str:
    """Open a panel as `+`, `,` and `?` do (`ade:panel`, routed by `js/main`): the focus lands inside it."""
    await person.page.eval(f"(document.dispatchEvent(new CustomEvent('ade:panel', {{detail: {name!r}}})), 1)")
    return await until(person.page, f"{OPEN} === {name!r}")                  # drawn


async def reset(person) -> None:
    """Back to the starting point: no panel (its own Esc), no file, the Session tab, both wings, the guide."""
    page = person.page                                                       # the page
    if await page.eval(OPEN):                                                # left open by a failed case
        await page.eval(OWN_FOCUS)                                           # the focus in the panel
        await person.key("Escape")                                           # its own Esc
    await command(page, "close-file")                                        # no file
    await command(page, "tab", '{tab: "session"}')                           # the Session tab
    for wing in ("bar", "menu"):                                             # every wing shown (two)
        await command(page, "wing", json.dumps({"wing": wing, "shown": True}))
    if await page.eval(f"{VIEW}.selected") != GUIDE:                         # the guide again
        await command(page, "select", json.dumps({"session": GUIDE, "now": True}))
    await until(page, f"{CLOSED} && {VIEW}.selected === {GUIDE!r} && {VIEW}.file === null && {VIEW}.wings.length === 2")
    await asyncio.sleep(0.3)                                                 # drawn, attached


async def press_from_bar(person, key: str) -> None:
    """Put the focus in the bar's list, then press `key`."""
    await person.page.eval("(document.getElementById('sessions').focus(), 1)")  # the key map applies there
    await person.key(key)                                                    # pressed


async def esc_after_click(person, selector: str) -> None:
    """A real click in the middle of `selector` (or at the pane's left margin for `beside`), then Esc."""
    page = person.page                                                       # the page
    where = [470, 500] if selector == "beside" else await page.eval(CENTRE_OF.format(selector))  # the probe's point
    await (await person.front()).mouse(where[0], where[1])                   # the focus leaves the panel's box
    await asyncio.sleep(0.2)                                                 # settled
    await person.key("Escape")                                               # Esc


ACTIONS = {                                                                  # what the person does → what it asks for
    "row": (lambda p: click_row(p, SHOP), f"{VIEW}.selected === {SHOP!r} && {IN_TERM}"),  # it got a pty
    "tree-file": (lambda p: click(p, "#files .tree-line .name", "README.md"), f"{VIEW}.file === 'README.md'"),
    "fold": (lambda p: click(p, "#controls .ctl[aria-label='Session alone']"), f"{VIEW}.wings.length === 0"),
    "tab-key": (lambda p: press_from_bar(p, "Tab"), "true"),               # Tab in a panel: the
                                                                             # panel stays open (`held` False)
    "enter": (lambda p: press_from_bar(p, "Enter"), IN_TERM),
    "esc-beside": (lambda p: esc_after_click(p, "beside"), "true"),
    "esc-top": (lambda p: esc_after_click(p, "#pane-title"), "true"),      # the panel's title in the line
    "esc-bar": (lambda p: esc_after_click(p, "#sessions .section-head .spacer"), "true"),
}


async def one_case(person, panel: str, action: str) -> list:
    """Open `panel`, do `action`: [the panel closed and the action done, where the focus is]."""
    page = person.page                                                       # the page
    await reset(person)                                                      # the starting point
    await open_panel(person, panel)                                          # the panel, the focus in it
    do, done = ACTIONS[action]                                               # the action and its effect
    await do(person)                                                         # done by the person
    try:
        held = await until(page, f"{CLOSED} && ({done})", timeout=3.0)       # closed, and done
    except AssertionError:                                                   # left open, or not done
        held = False                                                         # said in the table
    return [bool(held), await page.eval(ACTIVE)]                             # for the assertions


async def baseline_focus(person) -> dict:
    """Where a row click and a tree-file click leave the focus with no panel open."""
    page, seen = person.page, {}                                             # the page; what was found
    await reset(person)
    await click_row(person, SHOP)                                            # a row (it runs: it gets a pty)
    await until(page, f"{VIEW}.selected === {SHOP!r}")
    await until(page, IN_TERM, 3.0)                                          # the keys follow it
    seen["row"] = await page.eval(ACTIVE)                                    # the terminal's widget
    await reset(person)
    await click(person, "#files .tree-line .name", "README.md")              # a tree file
    await until(page, f"{VIEW}.file === 'README.md'")
    seen["tree-file"] = await page.eval(ACTIVE)                              # not the terminal
    return seen                                                              # compared with the panels' cases


async def ctrl_q_in_panel(person, panel: str) -> list:
    """Folded, `panel` open with the focus in it, Ctrl+Q: [closed, the wings back, how many `unfold` were sent]."""
    page = person.page                                                       # the page
    await reset(person)
    await command(page, "fold")                                              # the session alone
    await until(page, f"{VIEW}.wings.length === 0")
    await open_panel(person, panel)                                          # a panel over it, the focus inside
    await page.eval("(window.__sent.length = 0, 1)")                         # count from here
    await person.key("q", CTRL)                                              # the reserved chord
    await asyncio.sleep(0.8)                                                 # answered, drawn
    return [await page.eval(CLOSED), await page.eval(f"{VIEW}.wings.length"),
            await page.eval("window.__sent.filter((n) => n === 'unfold').length")]


async def esc_folded(person, seen: dict) -> None:
    """Folded with the focus outside the terminal: Esc brings back what the fold hid (a file and one wing of two)."""
    page = person.page                                                       # the page
    await reset(person)
    await command(page, "wing", '{wing: "menu", shown: false}')              # one wing shown
    await command(page, "open-file", '{path: "README.md"}')                  # and a file
    await until(page, f"{VIEW}.file === 'README.md' && {VIEW}.wings.length === 1")
    await command(page, "fold")                                              # all hidden, remembered
    await until(page, f"{VIEW}.wings.length === 0 && {VIEW}.file === null")
    await page.eval("(document.activeElement.blur(), 1)")                    # the focus outside the terminal
    await person.key("Escape")                                               # Esc
    await asyncio.sleep(0.8)                                                 # answered, drawn
    seen["esc-remembered"] = await page.eval(f"[[...{VIEW}.wings].sort(), {VIEW}.file]")


async def rule_checks(person, app) -> dict:
    """Esc at the start (nothing remembered), then every panel with every leaving action, Ctrl+Q, Esc folded."""
    page, seen = person.page, {}                                             # the page; what was found
    await page.viewport(1440, 900)                                           # the drawn window's size
    await page.eval("(document.activeElement.blur(), 1)")                    # folded at start; the focus outside
    await person.key("Escape")                                               # Esc: nothing was remembered
    try:
        seen["esc-start"] = await until(page, f"{VIEW}.wings.length === 2 && [...{VIEW}.wings].sort()", timeout=3.0)
    except AssertionError:                                                   # nothing came back
        seen["esc-start"] = await page.eval(f"[...{VIEW}.wings].sort()")     # as it stayed
    await unfolded(person, GUIDE)                                            # the guide selected and attached
    await page.eval(SENT)                                                    # count what is sent
    seen["baseline"] = await baseline_focus(person)                          # no panel: where the focus goes
    seen["cases"] = {f"{p}/{a}": await one_case(person, p, a) for p in PANELS for a in ACTIONS}
    seen["ctrl-q"] = {p: await ctrl_q_in_panel(person, p) for p in PANELS}
    await esc_folded(person, seen)                                           # what the fold hid
    await person.shot("panels-rule-end")
    return seen                                                              # for the assertions


def test_a_leaving_action_closes_the_panel_and_esc_goes_back(tmp_path, request):
    """A leaving action closes the panel, and Esc goes back, on the page."""
    seen = run_pair(tmp_path, request, ("whole",), rule_checks)              # one run
    print("SEEN", json.dumps(seen))                                          # every case, for a report (-s)
    # Catches: Esc doing nothing outside a panel's box and outside the terminal while the window is folded.
    assert seen["esc-start"] == ["bar", "menu"]                              # nothing remembered: both wings
    # Catches: a panel left over the session the person clicked, the file opened beside it, the window folded
    # under it, the tab switched or ↵ typed under it, Esc lost once the panel's box lost the focus.
    # The `tab` key never runs while a panel is open: the panel stays.
    assert {case: held for case, (held, _focus) in seen["cases"].items() if not held} == {f"{p}/tab-key": False
                                                                                           for p in PANELS}
    # Catches: a panel's own close moving the focus to the terminal after a click that leaves it elsewhere; and
    # a click on a row that got a pty leaving the keys in the list, where letters are commands.
    assert seen["baseline"]["row"] == "xterm-helper-textarea"                # the terminal's widget
    for panel in PANELS:                                                     # each panel
        assert seen["cases"][f"{panel}/row"][1] == seen["baseline"]["row"]   # the terminal, as with no panel
        assert seen["cases"][f"{panel}/tree-file"][1] == seen["baseline"]["tree-file"]  # not the terminal
    # Catches: Ctrl+Q dead inside a panel (its listener stops it), or sent twice by one press.
    assert seen["ctrl-q"] == {p: [True, 2, 1] for p in PANELS}
    # Catches: Esc deciding on its own what to bring back instead of the backend's `unfold`.
    assert seen["esc-remembered"] == [["bar"], "README.md"]


async def control_app() -> "tuple[asyncio.subprocess.Process, str, Path]":
    """The fake app with the scene `whole`, its standard error read for the control file's path (`CONTROL <path>`,
    printed by the scene `control` before the address); (process, address, control file)."""
    app = await asyncio.create_subprocess_exec(sys.executable, "-m", "tests.fakes.app", "--scene", "whole",
                                               cwd=str(REPO), stdout=asyncio.subprocess.PIPE,
                                               stderr=asyncio.subprocess.PIPE)  # both streams read
    line = (await asyncio.wait_for(app.stderr.readline(), 20)).decode()      # `CONTROL <path>`
    assert line.startswith("CONTROL "), line                                 # the scene's line
    asyncio.get_running_loop().create_task(app.stderr.read())                # the rest drained: never a full pipe
    address = (await asyncio.wait_for(app.stdout.readline(), 20)).decode()   # `ADDRESS <url>`
    return app, address.split(" ", 1)[1].strip(), Path(line.split(" ", 1)[1].strip())


async def outside(control: Path, name: str, args: dict) -> dict:
    """One outside command through `POST /control`, as `ade` sends it."""
    info = json.loads(control.read_text(encoding="utf-8"))                   # `{address, token, pid}`
    async with aiohttp.ClientSession() as http:                              # a client of its own
        response = await http.post(f"{info['address']}/control", json={"command": name, "args": args,
                                   "caller": None}, headers={"Authorization": f"Bearer {info['token']}"})
        return await response.json()                                         # the table's answer


async def guard_checks(person, control: Path) -> dict:
    """Esc in the terminal while folded; Esc while shown; an outside `select` under a panel."""
    page, seen = person.page, {}                                             # the page; what was found
    await unfolded(person, GUIDE)                                            # the guide selected and attached
    await command(page, "fold")                                              # folded
    await until(page, f"{VIEW}.wings.length === 0")
    await click(person, "#term")                                             # the focus in the terminal
    await asyncio.sleep(0.5)                                                 # attached, drawn
    await person.key("Escape")                                               # Esc: the session's
    seen["term"] = [await until(page, "window.__ade.screen().includes('^[')", timeout=3.0), await page.eval(f"{VIEW}.wings.length")]
    await command(page, "unfold")                                            # shown again
    await until(page, f"{VIEW}.wings.length === 2")                     # both wings (two)
    before = await page.eval(f"JSON.stringify({VIEW})")                      # shown, no panel
    await page.eval("(document.activeElement.blur(), 1)")                    # the focus outside the terminal
    await person.key("Escape")                                               # Esc
    await asyncio.sleep(0.8)                                                 # nothing to draw
    seen["shown"] = await page.eval(f"JSON.stringify({VIEW})") == before     # unchanged
    await open_panel(person, "settings")                                     # a panel open
    await asyncio.sleep(5.5)                                                 # past the quiet period of the last press
    seen["answer"] = await outside(control, "select", {"session": SHOP})     # another session selects a row
    seen["under"] = await until(page, f"{VIEW}.selected === {SHOP!r} && {OPEN}", timeout=3.0)  # the panel stays
    return seen                                                              # for the assertions


def test_guards_esc_in_the_terminal_esc_while_shown_and_an_outside_select(tmp_path, request):
    """Guards: what the rule must not take."""
    async def body():
        app, url, control = await control_app()                              # the scene `whole`, its control file
        person = AutoPerson(url, tmp_path / "evidence", tmp_path / "chrome-profile")  # headless, its own profile
        try:
            await person.start()                                             # Chrome, then the page on the code
            assert await person.wait_ready()                                 # the first state drawn
            return await guard_checks(person, control)                       # the guards
        finally:
            await person.stop()                                              # Chrome ends
            app.send_signal(signal.SIGTERM)                                  # the fake app ends
            assert await asyncio.wait_for(app.wait(), 10) == 0               # cleanly
    seen = asyncio.run(body())                                               # one run
    # Catches: Esc taken from the session while the window is folded (Claude Code interrupts with it).
    assert seen["term"] == [True, 0]                                         # the key arrived; still folded
    # Catches: Esc changing the view when nothing is folded and no panel is open.
    assert seen["shown"] is True
    # Catches: a push from another session closing the person's panel.
    assert seen["answer"]["ok"] is True and seen["under"] == "settings"
