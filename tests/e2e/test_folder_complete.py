"""Choosing a folder in the new-session panel, on the fake app with the scene `folders` (made-up folders under the fake
home `/home/user`) in headless Chrome at 1440×900: `~/` says the home and Tab lists its folders (no file, no hidden
one); a prefix narrows; Tab completes or opens the list and never leaves the field; Esc closes the list, then the
panel; a press and Enter go into a folder; hidden folders only after a dot; the browse control opens the folder dialog
(made up) and the field takes the folder as read; a folder that is not there says why on the dim line;
`~/a` typed, then `b` and Enter at once starts in `~/ab`'s absolute form. The field's box has the prompt box's height,
line and radius, its line the text colour while chosen; `.panel-new > .launch-line` is the one command line. The field
is clicked and its focus checked before anything is typed. No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_folder_complete.py [--shots DIR]
"""
import asyncio                                                               # pauses
import json                                                                  # values written into page scripts

import pytest                                                                # the `browser` marker

from tests.e2e.choice_page import choose                                     # a press in each choice row
from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome
from tests.e2e.test_settings import click                                    # a real click
from tests.e2e.test_window import until                                      # a page condition
from tests.start_choice import CHOICE                                        # every start's model and effort

pytestmark = pytest.mark.browser                                             # collected only with --e2e
HOME = ["ab", "alpha", "alpine", "beta", "Gamma", "work"]                    # the scene's folders, as listed
                                                                             # (`work` holds its sessions' folders)
NAMES = ("(() => { const l = document.querySelector('.folder-list'); if (!l || l.hidden) return null; return "
         "[...l.querySelectorAll('.folder-name:not(.cut)')].filter((e) => !e.hidden).map((e) => e.textContent); })()")
SAID = "(e => e ? e.textContent : null)(document.querySelector('.folder-said'))"  # the dim line (its own line)
FIELD = "document.querySelector('.other-folder').value"                      # what the field holds
ACTIVE = "(e => e.id || e.className)(document.activeElement)"                # where the focus is
CLEAR = "(e => (e.value = '', e.dispatchEvent(new Event('input')), 1))(document.querySelector('.other-folder'))"
BOX = """(() => { const q = (s) => document.querySelector(s), css = (s) => getComputedStyle(q(s));
  const role = (n) => { const d = document.createElement('i'); d.style.color = `var(--${n})`; document.body.append(d);
    const c = getComputedStyle(d).color; d.remove(); return c; };
  const b = css('.other-box'), p = css('.prompt-box');
  return { h: q('.other-box').getBoundingClientRect().height, ph: q('.prompt-box').getBoundingClientRect().height,
    line: b.borderTopWidth, pline: p.borderTopWidth, colour: b.borderTopColor, dim: role('dim'), accent: role('accent'),
    radius: b.borderBottomLeftRadius, pradius: p.borderBottomLeftRadius, text: css('.other-folder').color,
    field: q('.other-folder').getBoundingClientRect().height }; })()"""
SENT = """(() => { window.__started = []; const f = window.fetch; window.fetch = (url, opts) => {
  try { const b = JSON.parse((opts && opts.body) || 'null'); if (b && b.name === 'start') window.__started.push(b.args.folder); }
  catch (e) {} return f(url, opts); }; return 1; })()"""                     # what a start sends
COMMAND = ("fetch('command', {{method: 'POST', headers: {{'Content-Type': 'application/json'}}, "
           "body: JSON.stringify({{name: {!r}, args: {}}})}}).then((r) => r.json())")  # what a click would send


async def listed(page, expected, timeout: float = 3.0):
    """The names the open list shows once they are `expected`, or what it shows at the deadline (None: closed)."""
    try:
        await until(page, f"JSON.stringify({NAMES}) === {json.dumps(json.dumps(expected))}", timeout)
    except AssertionError:                                                   # not reached: what is there is said
        pass
    return await page.eval(NAMES)                                            # as drawn


async def open_new(person) -> None:
    """The new-session panel, as `+` opens it, and the focus in «another folder» (clicked, the focus checked)."""
    await person.page.eval("(document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'new'})), 1)")
    await until(person.page, "!!document.querySelector('.panel-new .other-box')")
    await focus_field(person)                                                # the field, chosen


async def focus_field(person) -> None:
    """A real click on the field, then its focus checked: nothing is typed elsewhere (a key there is a command)."""
    await click(person, ".other-folder")                                     # the field
    assert await person.page.eval("document.activeElement === document.querySelector('.other-folder')"), "no focus"


async def typed(person, text: str) -> None:
    """The field emptied (its focus checked), then `text` typed key by key; the pause and the answer let pass."""
    await focus_field(person)                                                # clicked, focus checked
    await person.page.eval(CLEAR)                                            # emptied
    await person.type(text)                                                  # typed
    await asyncio.sleep(0.45)                                                # the pause, then the answer


async def typing(person, seen: dict) -> None:
    """`~/` and Tab, a prefix, Tab completing and opening, Esc on the list, Tab into one folder, Tab with nothing."""
    page = person.page                                                       # the page
    await person.type("~/")                                                  # the home
    await asyncio.sleep(0.45)                                                # read
    seen["home-said"], seen["home-typing"] = await page.eval(SAID), await page.eval(NAMES)  # no list while typing
    await person.key("Tab")                                                  # the list, its folders
    seen["home"] = await listed(page, HOME)
    await person.type("a")                                                   # a prefix: the list closes
    await asyncio.sleep(0.45)
    seen["a-typing"] = await page.eval(NAMES)                                # closed by the typed character
    await person.key("Tab")                                                  # nothing to add: the list
    seen["a"] = await listed(page, ["ab", "alpha", "alpine"])
    await person.type("l")                                                   # narrower
    await asyncio.sleep(0.45)
    await person.key("Tab")                                                  # their common beginning, and the list
    seen["tab"] = [await until(page, f"{FIELD} === '~/alp' && {FIELD}"), await page.eval(ACTIVE),
                   await listed(page, ["alpha", "alpine"])]                  # as typed
    await person.key("Escape")                                               # the list closes, the panel stays
    seen["esc-list"] = [await page.eval(NAMES), await page.eval("!document.getElementById('panel').hidden")]
    await person.type("h")                                                   # one left
    await asyncio.sleep(0.45)
    await person.key("Tab")                                                  # into it
    seen["tab-one"] = await until(page, f"{FIELD} === '~/alpha/' && {FIELD}")
    await asyncio.sleep(0.5)                                                 # read again
    await person.key("Tab")                                                  # nothing under it: Tab stays
    await asyncio.sleep(0.4)
    seen["tab-nothing"] = [await page.eval(FIELD), await page.eval(NAMES), await page.eval(ACTIVE)]


async def going_in(person, seen: dict) -> None:
    """A press and Enter go into a folder; hidden ones after a dot; a folder not there; Esc with no list."""
    page = person.page                                                       # the page
    await typed(person, "~/")                                                # the home
    await person.key("Tab")                                                  # its list
    await listed(page, HOME)
    await click(person, ".folder-list .folder-name", "beta")                 # a press on a folder
    seen["click"] = [await until(page, f"{FIELD} === '~/beta/' && {FIELD}"), await page.eval(NAMES)]  # in; closed
    await asyncio.sleep(0.4)
    await person.key("Tab")                                                  # its one folder
    seen["tab-in"] = await until(page, f"{FIELD} === '~/beta/inner/' && {FIELD}")
    await typed(person, "~/")                                                # the home again
    await person.key("Tab")
    await listed(page, HOME)
    await person.key("ArrowDown")                                            # highlighted
    seen["down"] = await page.eval("(e => e && e.textContent)(document.querySelector('.folder-name.on'))")
    await person.key("Enter")                                                # into it
    seen["enter"] = [await until(page, f"{FIELD} === '~/ab/' && {FIELD}"), await page.eval(NAMES)]
    await typed(person, "~/.")                                               # a dot asks for the hidden ones
    await person.key("Tab")                                                  # one: into it
    seen["hidden"] = await until(page, f"{FIELD} === '~/.hidden-one/' && {FIELD}")
    await typed(person, "~/nowhere/")                                        # not there
    seen["missing"] = [await until(page, f"(t => t && t.includes('no such') && t)({SAID})"), await page.eval(NAMES)]
    await person.key("Tab")                                                  # nothing to complete, nothing opens
    await asyncio.sleep(0.4)
    seen["missing-tab"] = [await page.eval(FIELD), await page.eval(NAMES)]
    await person.key("Escape")                                               # no list: the panel
    seen["esc-panel"] = await until(page, "document.getElementById('panel').hidden")


async def icon_and_start(person, seen: dict) -> None:
    """The browse icon; then `~/a`, `b` and Enter at once: the start sent, and the pane's note."""
    page = person.page                                                       # the page
    await open_new(person)                                                   # again
    await page.eval(CLEAR)
    await choose(person, CHOICE["model"], CHOICE["effort"])                  # a start says both
    await click(person, ".other-box .browse")                                # the dialog
    seen["icon"] = [await until(page, f"{FIELD} === '~/work/zephyr' && {FIELD}", 5.0), await page.eval(ACTIVE)]
    await typed(person, "~/a")                                               # an answer for `~/a` drawn
    await until(page, f"{SAID} === '~/ab'")                                  # where Enter leads from it
    await page.eval(SENT)                                                    # what a start sends, from here
    await person.type("b")                                                   # inside the pause …
    await person.key("Enter")                                                # … Enter at once: it waits for `~/ab`
    seen["sent"] = await until(page, "window.__started.length && window.__started", 5.0)
    seen["note"] = await until(page, "(e => e && e.textContent.startsWith('not started') && e.textContent)"
                                     "(document.querySelector('.term-note'))", 15.0)


async def complete_checks(person, app) -> dict:
    """The box's look, typing, going in, the icon, a start."""
    page, seen = person.page, {}                                             # the page; what was found
    await page.viewport(1440, 900)                                           # the drawn window's size
    await page.eval(COMMAND.format("corners", '{value: "round"}'))           # a radius to compare
    await until(page, "window.__ade.state().settings.values.corners === 'round'")
    await page.eval("(document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'new'})), 1)")
    await until(page, "!!document.querySelector('.panel-new .other-box')")
    seen["dims"] = await page.eval("[...document.querySelectorAll('.panel-new > .launch-line')].map((e) => e.dataset.line)")
    seen["idle"] = await page.eval(BOX)                                      # not chosen
    await focus_field(person)                                                # chosen
    seen["chosen"] = await page.eval(BOX)
    await person.shot("folder-complete-box")
    await typing(person, seen)
    await going_in(person, seen)
    await icon_and_start(person, seen)
    await page.eval(COMMAND.format("corners", '{value: "square"}'))         # as it was
    return seen                                                              # for the assertions


def test_choosing_a_folder_in_the_new_session_panel(tmp_path, request):
    """Choosing a folder, and the field's box."""
    seen = run_pair(tmp_path, request, ("folders",), complete_checks)        # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: the field without the prompt box's outline, or the inverse block kept (its placeholder lost); chosen,
    # the field has the keys: its box is the one line in the accent (accent.css).
    idle, chosen = seen["idle"], seen["chosen"]                              # the box, then chosen
    assert (idle["h"], idle["line"], idle["radius"], idle["field"]) == (idle["ph"], idle["pline"], idle["pradius"], 32)
    assert idle["radius"] != "0px" and idle["colour"] == idle["dim"] and chosen["colour"] == chosen["accent"]
    # Catches: a second command line, or one whose `data-line` (what the real-run interlock reads) is not whole.
    assert len(seen["dims"]) == 1 and seen["dims"][0].startswith("claude --bg · ")
    # Catches: a file or a hidden folder named, `~` not read as the home, a prefix ignored; a list opened
    # while typing, or the dim line saying anything but where Enter leads (`~/` is the home itself: `~`).
    assert (seen["home-said"], seen["home-typing"], seen["home"]) == ("~", None, HOME)
    assert seen["a-typing"] is None and seen["a"] == ["ab", "alpha", "alpine"]
    # Catches: Tab that does not complete, rewrites `~` into the home's path (the field keeps the form
    # typed, as the person's shell does), or takes the focus from the field.
    assert seen["tab"] == ["~/alp", "other-folder", ["alpha", "alpine"]] and seen["tab-one"] == "~/alpha/"
    # Catches: Esc that closes the panel with the list; (inverted on purpose) Tab going on to the prompt when
    # nothing completes: it stays in the field, writing nothing and opening nothing.
    assert seen["esc-list"] == [None, True] and seen["tab-nothing"] == ["~/alpha/", None, "other-folder"]
    assert seen["click"] == ["~/beta/", None] and seen["tab-in"] == "~/beta/inner/"  # a press goes in, as typed
    assert seen["down"] == "ab" and seen["enter"] == ["~/ab/", None]          # ↓ then Enter, as typed
    assert seen["hidden"] == "~/.hidden-one/"                                # a dot asks for it
    # Catches: a missing folder drawn as an empty one in silence, or said anywhere but the dim line.
    assert seen["missing"][0] == "~/nowhere/: no such folder" and seen["missing-tab"] == ["~/nowhere/", None]
    assert seen["esc-panel"] is True                                         # Esc with no list: the panel
    assert seen["icon"] == ["~/work/zephyr", "other-folder"]                 # the dialog's folder, as read
    # Catches: a start sent `~/a` (an older answer) or `~/ab` (refused: start takes an absolute path).
    assert seen["sent"] == ["/home/user/ab"]
    assert seen["note"] == "not started: no new session is listed for /home/user/ab"  # the pane names the folder
