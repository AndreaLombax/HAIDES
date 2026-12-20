"""The page draws what changed, and a press survives a push, in
headless Chrome on the fake app with the scene `pane`, whose flipping row changes its words every second. A push that
changes nothing drawn makes no mutation under `#bar`, `#keymenu`, `#strip` (there is no `#topline`; the line
over the session draws the tab a push changes); a push that changes one row's
words mutates inside that row only; a pointer pressed on a row and released after a push (that changed another row, or
that row itself) selects it; the list's scroll place and the hovered row are kept across a push. No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_pane_draws.py [--shots DIR]
"""
import asyncio                                                               # pauses
import json                                                                  # values written into page scripts

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.native_page import NOT_ABOVE, SESSIONS, read, turn          # the list scrolled by the browser
from tests.e2e.pane_page import (FLIPPER, PLAIN, command, press, release, row_centre,  # the scene's rows
                                 show_row)                                   # and the list's own moves
from tests.e2e.test_window import until                                      # a page condition
from tests.e2e.test_list_end import window                               # the window at another size, laid out

pytestmark = pytest.mark.browser                                             # collected only with --e2e
WATCH = """(() => { window.__muts = []; const regions = ['bar', 'keymenu', 'strip'];
  window.__obs = new MutationObserver((records) => { for (const r of records) {
    const t = r.target.nodeType === 1 ? r.target : r.target.parentElement;
    const row = t && t.closest('#sessions .row');
    window.__muts.push({region: regions.find((id) => document.getElementById(id).contains(r.target)) || '?',
                        row: row ? row.dataset.key : null, type: r.type}); } });
  for (const id of regions) window.__obs.observe(document.getElementById(id),
    {subtree: true, childList: true, attributes: true, characterData: true});
  return 1; })()"""                                                          # every change under the three regions
STOP_WATCH = "(window.__obs.disconnect(), window.__muts)"                    # what changed meanwhile
WORDS = "(k => window.__ade.state().rows.find((r) => r.key === k).words)(%r)"  # a row's words as pushed
FIRST = f"[...document.querySelectorAll('#sessions .row')].find({NOT_ABOVE}).dataset.key"  # the first row in view
SHOWN = f"[...document.querySelectorAll('#sessions .row')].filter({NOT_ABOVE}).map((r) => r.dataset.key)"  # in view
HOVER = "(e => e && e.dataset.key)(document.querySelector('#sessions .row:hover'))"  # the row under the pointer


async def next_flip(page) -> None:
    """Wait until the flipping row's words change once (one push that changed it)."""
    words = await page.eval(WORDS % FLIPPER)                                 # as now
    await until(page, f"{WORDS % FLIPPER} !== {json.dumps(words)}", 5.0)     # changed by a push
    await asyncio.sleep(0.2)                                                 # drawn


async def quiet_push(person, seen: dict) -> None:
    """The flipping row stopped; a push that changes nothing the three regions draw (the tab): no mutation there."""
    page = person.page                                                       # the page
    await command(page, "stop", {"session": FLIPPER})                        # its words stop changing
    await until(page, f"{WORDS % FLIPPER} === 'stopped'")                    # listed so
    await asyncio.sleep(1.5)                                                 # its move drawn, polls quiet
    await page.eval(WATCH)                                                   # from here
    await command(page, "tab", {"tab": "diff"})                              # a push: the tab only
    await until(page, "window.__ade.state().view.tab === 'diff'")            # drawn
    await asyncio.sleep(1.5)                                                 # a poll or two as well
    seen["quiet"] = await page.eval(STOP_WATCH)                              # nothing, under the three
    await command(page, "tab", {"tab": "session"})                           # back


async def one_row(person, seen: dict) -> None:
    """The flipping row runs again; over three of its pushes, every mutation is inside its row."""
    page = person.page                                                       # the page
    await command(page, "restart", {"session": FLIPPER})                     # it flips again
    await until(page, f"{WORDS % FLIPPER} !== 'stopped'")                    # listed so
    await asyncio.sleep(1.5)                                                 # its move back drawn
    await page.eval(WATCH)                                                   # from here
    for _ in range(3):                                                       # three flips
        await next_flip(page)
    seen["flips"] = await page.eval(STOP_WATCH)                              # inside that row only


async def press_across(person, seen: dict) -> None:
    """A row pressed, a push changes another row, released; then the flipping row pressed, a push changes it,
    released: both selected."""
    page = person.page                                                       # the page
    for name, key in (("other", PLAIN[1]), ("same", FLIPPER)):               # the two cases
        await show_row(page, key)                                            # in view
        x, y = await row_centre(page, key)                                   # its middle
        await press(page, x, y)                                              # down
        await next_flip(page)                                                # a push meanwhile
        await release(page, x, y)                                            # up
        seen[name] = await until(page, f"window.__ade.state().view.selected === {key!r} && {key!r}", 5.0)
        await asyncio.sleep(0.6)                                             # its answer


async def place_and_hover(person, seen: dict) -> None:
    """The list turned one turn of the browser's wheel from its top, the pointer resting on a row in view: a push keeps
    both (the place read as the list's `scrollTop`)."""
    page = person.page                                                       # the page
    await window(person, 1440, 420)                                          # a window the list overflows: the bar's
    # balance gives the list all it needs at 900 px, and a list that
    # fits has no place to keep
    await turn(page, SESSIONS, -100000)                                      # back to the top
    first = (await turn(page, SESSIONS, 100))["top"]                         # then one turn down: its place
    shown = await page.eval(SHOWN)                                           # every row in view
    key = next(k for k in shown[1:] if k != FLIPPER)                         # one to rest on, not the flipping one
    x, y = await row_centre(page, key)                                       # its middle
    await page.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y})  # hovered
    await asyncio.sleep(0.2)                                                 # drawn
    await page.eval("(window.__hovered = document.querySelector('#sessions .row:hover'), 1)")  # that element
    hovered = await page.eval(HOVER)                                         # its key
    await next_flip(page)                                                    # a push
    await next_flip(page)                                                    # and another
    seen["place"] = [first, (await read(page, SESSIONS))["top"]]             # the same place
    seen["hover"] = [key, hovered, await page.eval(HOVER),                   # the same row, the same element
                     await page.eval("document.querySelector('#sessions .row:hover') === window.__hovered")]


async def checks(person, app) -> dict:
    """The four cases, the manager unfolded."""
    seen = {}                                                                # what was found
    await unfolded(person)                                                   # the manager
    await quiet_push(person, seen)
    await one_row(person, seen)
    await press_across(person, seen)
    await place_and_hover(person, seen)
    return seen                                                              # for the assertions


def test_the_page_draws_what_changed_and_a_press_survives_a_push(tmp_path, request):
    """No mutation for a push that draws nothing new; one row's mutations inside it; presses across pushes; the
    list's place and the hovered row kept."""
    seen = run_pair(tmp_path, request, ("pane",), checks)                    # one run
    # Catches: every push rebuilding the rows, the section head, the strip, the top line, the key menu.
    assert seen["quiet"] == [], seen["quiet"][:10]
    # Catches: a push that changes one row's words rebuilding the others (and the element under a pressed pointer).
    assert seen["flips"] and {(m["region"], m["row"]) for m in seen["flips"]} == {("bar", FLIPPER)}, seen["flips"][:10]
    # Catches («skips the click»): a press whose down and up straddle a push lost.
    assert (seen["other"], seen["same"]) == (PLAIN[1], FLIPPER)
    # Catches: a push scrolling the list back (its place read after a real turn: 100 px), or the hovered row
    # replaced under a resting pointer.
    key = seen["hover"][0]                                                   # the row rested on
    assert seen["place"] == [100, 100] and seen["hover"] == [key, key, key, True], seen
