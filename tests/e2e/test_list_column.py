"""The lists' right-hand column, in headless Chrome at 1440×900 on the fake app. No session is started.

- The Artifacts arrow (scene `files`, row `00000002` selected; the person: «artifact arrow on hovering should be
  teal»): at rest the arrow and the page's own icon are dim; with the pointer on the page's row the arrow's drawing is
  the accent (read once the 120 ms change ended) and the page's own icon stays dim; with «Coloured labels» both stay
  dim under the pointer.
- The session's dot (scene `dots`: a dot of every kind; the person: «the dots of the session should be slightly bigger
  to match all the "column" elements»): drawn at 1.25 times its line's font in the four places a session's dot is
  drawn (the list's rows, the switcher's entries, the notice's line, the help panel's legend), and none of them taller
  than before: a row 55 px, an entry 55 px, the notice's line 28 px, a legend's line 24 px.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_list_column.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.switcher_page import BOX, SHUT, blurred, chord, opened        # the session switcher, opened
from tests.e2e.test_quiet_colours import ROLE                                # a role variable as the page draws it
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
ROW = "00000002"                                                             # the scene's row with pages
ARROW = """(() => { const p = document.querySelector('#artifacts .page'); if (!p) return null;
  return [getComputedStyle(p.querySelector('.go svg')).color, getComputedStyle(p.querySelector(':scope > svg')).color,
    !!document.querySelector('#artifacts .page:hover')]; })()"""             # the arrow, the page's icon, hovered
CENTRE = """(b => [b.left + b.width / 2, b.top + b.height / 2])(document.querySelector('#artifacts .page')
  .getBoundingClientRect())"""                                               # the first page's row, its middle
DOTS = """((sel) => [...document.querySelectorAll(sel)].map((d) => {
  const line = d.closest('.row, .notice-line, .help-row'); return [Math.round(parseFloat(getComputedStyle(d).fontSize) / parseFloat(getComputedStyle(d.parentElement).fontSize)
    * 1000) / 1000, Math.round(line.getBoundingClientRect().height * 100) / 100, d.textContent]; }))"""  # ratio, height
NOTICE = """(async () => { const notice = await import(new URL('js/notice.js', document.baseURI).href);
  const s = window.__ade.state(); const row = s.rows.find((r) => r.key !== s.view.selected);
  notice.render(s, [{key: row.key, kind: 'needs', number: 1}]); return row.key; })()"""  # one line, by the page's code


async def arrow(person, _app) -> dict:
    """At rest, under the pointer, then under the pointer with «Coloured labels»."""
    page, seen = person.page, {}                                             # the page; per step
    await unfolded(person, ROW)                                              # the bar shown, the row selected
    await until(page, "!!document.querySelector('#artifacts .page .go svg')", 15.0)  # its pages listed
    await settle(0.5)                                                        # drawn
    seen["roles"] = {name: await page.eval(f"{ROLE}({name!r})") for name in ("accent", "dim")}  # the two colours
    seen["rest"] = await page.eval(ARROW)                                    # the pointer away
    x, y = await page.eval(CENTRE)                                           # the first page's row
    await page.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y})  # the pointer on it
    accent = seen["roles"]["accent"]                                         # what the arrow turns to
    seen["hover"] = await until(page, f"(v => v && v[0] === {json.dumps(accent)} && v)({ARROW})", 5.0)  # once changed
    await person.shot("column-01-artifacts-hover")
    await page.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": 900, "y": 500})  # the pointer away
    assert (await command(page, "colours", {"value": "coloured"}))["ok"]     # «Coloured labels»
    await until(page, "window.__ade.state().settings.values.colours === 'coloured'")  # as pushed
    await page.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y})  # the pointer on it again
    await settle(0.4)                                                        # past any change
    seen["coloured"] = await page.eval(ARROW)                                # under the pointer
    return seen                                                              # for the assertions


def test_the_artifacts_arrow_takes_the_accent_under_the_pointer_and_the_page_s_icon_stays_dim(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("files",), arrow)                    # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    accent, dim = seen["roles"]["accent"], seen["roles"]["dim"]              # the two colours
    # Catches: an arrow or an icon lit at rest.
    assert seen["rest"] == [dim, dim, False]
    # Catches (the remark): the arrow's drawing kept dim by a rule meant for the page's own icon, or that icon lit too.
    assert seen["hover"] == [accent, dim, True]
    # Catches: the accent under the pointer in «Coloured labels», where the quiet touch does not apply.
    assert seen["coloured"] == [dim, dim, True]


async def dots(person, _app) -> dict:
    """The dot in the list, the switcher's box, the notice's line and the help panel's legend."""
    page, seen = person.page, {}                                             # the page; per step
    await unfolded(person)                                                   # the manager, nothing selected
    await until(page, "document.querySelectorAll('#sessions .row .dot').length === 6", 15.0)  # every kind drawn
    await settle(0.5)                                                        # drawn
    seen["list"] = await page.eval(f"{DOTS}('#sessions .row .dot')")         # the list's rows
    await blurred(page); await chord(page); await opened(page)               # the switcher's box
    seen["switcher"] = await page.eval(f"{DOTS}('.switcher .switch-entry .dot')")  # its entries
    seen["box"] = bool(await page.eval(BOX))                                 # it was open
    await person.key("Escape"); await until(page, SHUT)                      # closed
    seen["notice_row"] = await page.eval(NOTICE)                             # one line drawn
    seen["notice"] = await until(page, f"(l => l.length && l)({DOTS}('#notice .notice-line .dot'))", 5.0)
    await person.shot("column-02-notice")
    await page.eval("(document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'help'})), 1)")  # `?`'s action
    await until(page, "document.querySelectorAll('.panel-help .help-legend .help-row').length === 6", 10.0)
    seen["legend"] = await page.eval(f"{DOTS}('.panel-help .help-legend .help-row .dot')")  # its five dots
    return seen                                                              # for the assertions


def test_the_session_s_dot_is_a_quarter_larger_wherever_it_is_drawn_and_no_line_grows(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("dots",), dots)                      # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: the dot at the line's font (the remark: undersized), or at another size in one of the four places.
    for place, height in (("list", 55), ("switcher", 55), ("notice", 28), ("legend", 24)):  # each place
        assert seen[place] and all(d[0] == 1.25 for d in seen[place]), (place, seen[place])
        # Catches: a line made taller by the larger glyph (the rows below would move).
        assert all(d[1] == height for d in seen[place]), (place, seen[place])
    assert len(seen["list"]) == 6 and len(seen["legend"]) == 5 and seen["box"]  # every kind; the box was open
