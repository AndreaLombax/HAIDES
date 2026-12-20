"""Help at the top, beside the enlarge control (the person: «What to put on top for whoever who doesn't get our
framework near the enlarge button?»), and the key menu's arrow drawn, not typed. In headless Chrome on the fake app
with the scene `whole` at 1440×900, the guide's row attached; no session is started.

1. In the manager, the line over the session ends with a `?` control, then the fold control: a drawing in a 24 px box,
   its title «Help: what each part does»; a press opens the help panel, as the key `?` does, and takes no focus, so
   that the panel's Esc gives the keys back where they were (the list).
2. In the session alone, the window's top bar holds the same `?` before the way back, shown at rest (no pointer move
   first): a press opens the help panel too, so that help stays one press away while the key menu is hidden.
3. The key menu's arrow is a drawn chevron, not a font's glyph: pointing down while the setting `key_menu` is shown,
   up in the peek while it is hidden, its drawing's centre within 1 px of its box's centre.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_help_control.py [--shots DIR]
"""
import asyncio                                                               # the browser and the app's process
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import CTRL                                               # modifier bits
from tests.e2e.peek_page import attach_guide, move, window                  # the guide attached; the pointer
from tests.e2e.test_menu_arrow import pictures, rest_at_the_bottom          # where the pictures go; the menu's peek
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
WORDS = "Help: what each part does"                                          # the control's title
HELP = """(sel => { const c = document.querySelector(sel); if (!c) return null; const r = c.getBoundingClientRect();
  return {title: c.title, label: c.getAttribute('aria-label'), text: c.textContent, icon: !!c.querySelector('svg.icon'),
    w: r.width, h: r.height, cx: r.left + r.width / 2, cy: r.top + r.height / 2,
    seen: getComputedStyle(c).visibility === 'visible' && c.getClientRects().length > 0,
    next: c.nextElementSibling ? c.nextElementSibling.getAttribute('aria-label') : null}; })"""  # one `?` as drawn
CONTROLS = "[...document.querySelectorAll('#controls .ctl')].map((c) => c.getAttribute('aria-label'))"
PANEL = ("(p => !p.hidden && document.getElementById('pane').dataset.panel === 'help')"
         "(document.getElementById('panel'))")                               # the help panel open
ALONE = "document.getElementById('app').hasAttribute('data-alone')"           # the session alone
KEYS = """(a => !a ? null : a.closest('#sessions') ? 'list' : a.closest('#term') ? 'terminal' : a.id || a.tagName)(
  document.activeElement)"""                                               # where the keys are
ARROW = """(() => { const a = document.querySelector('#keymenu .menu-arrow'); if (!a) return null;
  const p = a.querySelector('svg.icon path'), b = a.getBoundingClientRect();
  const out = {text: a.textContent, title: a.title, w: b.width, h: b.height, cx: b.left + b.width / 2,
    cy: b.top + b.height / 2, path: !!p};
  if (p) { const g = p.getBoundingClientRect(), length = p.getTotalLength();
    out.dx = Math.round((g.left + g.width / 2 - out.cx) * 100) / 100;
    out.dy = Math.round((g.top + g.height / 2 - out.cy) * 100) / 100;
    out.points = p.getPointAtLength(length / 2).y > p.getPointAtLength(0).y ? 'down' : 'up'; }
  return out; })()"""                                                        # the arrow: drawn, centred, which way


async def press(person, seen: dict) -> None:
    """A real press and release at the middle of what `seen` measured."""
    await (await person.front()).mouse(seen["cx"], seen["cy"])               # pressed and released


async def opens_help(person) -> list:
    """[whether the help panel opened (bounded), where the keys are once Esc closed it again]."""
    page = person.page                                                       # the page
    try:
        await until(page, PANEL, 5.0)                                        # open
    except AssertionError:                                                   # never opened
        return [False, await page.eval(KEYS)]
    await person.shot("help-control-panel-open")
    await person.key("Escape")                                               # closed
    await until(page, "document.getElementById('panel').hidden", 5.0)        # gone
    await asyncio.sleep(0.4)                                                 # drawn
    return [True, await page.eval(KEYS)]


async def checks(person) -> dict:
    """The session alone's top bar; the manager's line; the key menu's arrow, shown and in the peek."""
    page, seen = person.page, {}                                             # the page; per case
    await attach_guide(page)                                                 # every wing hidden: the session alone
    await until(page, ALONE)                                                 # as decided by the page
    seen["corner"] = await page.eval(f"{HELP}('#topbar .help-ctl')")         # the top bar's `?`, at rest
    if seen["corner"]:                                                       # there is one to press
        seen["corner"] = await until(page, f"(c => c && c.seen && c)({HELP}('#topbar .help-ctl'))", 5.0)
        await person.shot("help-control-01-alone")
        await move(page, seen["corner"]["cx"], seen["corner"]["cy"]); await press(person, seen["corner"])
        seen["corner_opens"] = await opens_help(person)                      # the help panel
    await person.key("q", CTRL)                                              # the manager
    await until(page, "!document.getElementById('bar').hidden && !document.getElementById('keymenu').hidden")
    await asyncio.sleep(0.5)                                                 # drawn
    seen["controls"] = await page.eval(CONTROLS)                             # the line's right end
    seen["line"] = await page.eval(f"{HELP}('#controls .help-ctl')")         # its `?`
    await person.shot("help-control-02-line")
    if seen["line"]:                                                         # there is one to press
        seen["line_from"] = await page.eval(KEYS)                            # the keys in the list
        await press(person, seen["line"])                                    # pressed
        seen["line_opens"] = await opens_help(person)                        # the help panel
    seen["shown"] = await page.eval(ARROW)                                   # the arrow, the setting shown
    await person.shot("help-control-03-arrow-down")
    await press(person, seen["shown"])                                       # the setting hidden
    await until(page, "window.__ade.state().settings.values.key_menu === 'hidden'", 5.0)
    await rest_at_the_bottom(page)                                           # the menu seen in its peek
    seen["peeked"] = await page.eval(ARROW)                                  # the arrow there
    await person.shot("help-control-04-arrow-up")
    await press(person, seen["peeked"])                                      # the setting shown again
    await until(page, "window.__ade.state().settings.values.key_menu === 'shown'", 5.0)
    return seen


def test_help_at_the_top_and_the_arrow_drawn(tmp_path, request):
    """Every value read once, then judged."""
    async def body():
        async with window(tmp_path) as person:                               # every wing hidden
            pictures(person, request)                                        # where the pictures go
            return await checks(person)                                      # the checks
    seen = asyncio.run(body())                                               # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: no `?` in the line, one after the fold control, or one typed instead of drawn in a 24 px box.
    assert seen["controls"] == [WORDS, "Session alone"]
    line = seen["line"]                                                      # as measured
    assert (line["title"], line["label"], line["text"], line["icon"]) == (WORDS, WORDS, "", True)
    assert (line["w"], line["h"], line["next"]) == (24, 24, "Session alone")
    # Catches: a `?` in the line that opens nothing (or another panel), or one whose press takes the focus, so that
    # the panel's Esc hands the keys to the terminal instead of the list they came from.
    assert seen["line_from"] == "list" and seen["line_opens"] == [True, "list"]
    # Catches: no `?` in the top bar with the session alone (help out of reach with the key menu hidden), or one that
    # opens nothing.
    corner = seen["corner"]                                                  # as measured, at rest
    assert corner is not None and (corner["title"], corner["icon"], corner["next"]) == (WORDS, True, "Back")
    assert (corner["w"], corner["h"]) == (24, 24) and seen["corner_opens"] == [True, "terminal"]  # keys back
    # Catches: the arrow typed with a font's glyph (sitting at the font's heights), not centred, or pointing the
    # wrong way for the setting.
    for case, way, title in (("shown", "down", "Hide the key menu"), ("peeked", "up", "Keep the key menu shown")):
        a = seen[case]                                                       # as measured
        assert (a["text"], a["path"], a["points"], a["title"], a["w"], a["h"]) == ("", True, way, title, 24, 24), case
        assert abs(a["dx"]) <= 1 and abs(a["dy"]) <= 1, case
