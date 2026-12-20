"""The edge peek at the left and bottom edges, on the fake app with the scene `whole` as it starts
(every wing hidden), the guide's row attached: the pointer resting at an edge shows that region over the centre, the
centre keeps its box to the pixel, the terminal its size, the view is not written, nothing is sent and the keyboard
focus stays; a press inside acts as in the region shown; out of it, the peek goes. The top edge opens nothing since
the top line's region went. No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_peek_edges.py
"""
import asyncio                                                               # the browser and the app's process
import json                                                                  # values written into page scripts

import pytest                                                                # the `browser` marker

from tests.e2e.peek_page import (REGIONS, attach_guide, centre, focus, gone, move, none_after_a_second, peeked,  # the
                                 record_sent, settled, window)               # shared parts of the peek's checks
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
EDGES = {"left": (0, 450), "bottom": (720, 899)}                            # a rest at each edge, 1440x900
HIT = """(id => { const e = document.getElementById(id), r = e.getBoundingClientRect();
  const t = document.getElementById('term').getBoundingClientRect();
  const x0 = Math.max(r.left, t.left), x1 = Math.min(r.right, t.right), y0 = Math.max(r.top, t.top), y1 = Math.min(r.bottom, t.bottom);
  if (x0 >= x1 || y0 >= y1) return 'not over the terminal';
  return e.contains(document.elementFromPoint((x0 + x1) / 2, (y0 + y1) / 2)); })"""  # a point of the peek over the terminal
ROWS_SHOWN = "[...document.querySelectorAll('#sessions .row')].filter((r) => r.offsetParent && r.offsetHeight).length"
ROW_AT = """(i => { const r = document.querySelectorAll('#sessions .row')[i].getBoundingClientRect();
  return [r.left + r.width / 2, r.top + r.height / 2]; })"""                 # the middle of a row, as drawn


async def one_edge(page, side: str) -> dict:
    """Rest at `side`'s edge until its region is peeked; what the page shows then and a second later."""
    seen = {"base": await centre(page), "view": await page.eval("JSON.stringify(window.__ade.state().view)"),
            "focus": await focus(page)}                                     # before the pointer moves
    await record_sent(page)                                                  # every command from now on
    await move(page, 720, 450)                                               # in the middle first
    await move(page, *EDGES[side])                                           # at the edge, resting
    seen["peeked"] = await peeked(page, side)                                # shown (bounded at 10 s)
    await settled(page, side)                                                # its slide in ended, in the page
    seen["hit"] = await page.eval(f"{HIT}({json.dumps(REGIONS[side])})")  # drawn over the terminal
    seen["centre"] = await centre(page)                                      # the centre now
    await asyncio.sleep(1.0)                                                 # still resting there
    seen["still"] = await page.eval(f"document.getElementById({json.dumps(REGIONS[side])}).classList.contains('peek')")
    seen["view_after"] = await page.eval("JSON.stringify(window.__ade.state().view)")  # the shared view
    seen["sent"] = await page.eval("window.__sent.slice()")                  # what the page sent
    seen["focus_after"] = await focus(page)                                  # the keyboard focus
    seen["centre_later"] = await centre(page)                                # and the centre a second later
    return seen                                                              # for the assertions


async def press_a_row(page, person, key: str) -> dict:
    """With the bar peeked: into the peek, press another row; then out of the peek."""
    seen = {}                                                                # what was found
    x, y = await page.eval(f"{ROW_AT}(0)")                                   # the first row, another than the guide's
    await move(page, x, y)                                                   # into the peek
    await (await person.front()).mouse(x, y)                                 # pressed and released
    other = await page.eval("window.__ade.state().rows[0].key")              # its key
    seen["selected"] = await until(page, f"window.__ade.state().view.selected === {json.dumps(other)}")
    seen["still"] = await page.eval("document.getElementById('bar').classList.contains('peek')")  # the pointer in it
    await move(page, 900, 450)                                               # out of the peek
    seen["gone"] = await gone(page, "left")                                  # gone (bounded at 10 s)
    seen["pane"] = (await centre(page))["pane"]                              # the pane's box
    return seen                                                              # for the assertions


def check_edge(seen: dict, side: str) -> None:
    """The common assertions of one edge's peek."""
    assert seen["peeked"] is True and seen["hit"] is True                    # shown, drawn over the terminal
    assert seen["centre"] == seen["base"] == seen["centre_later"], side      # the centre to the pixel, the size too
    assert seen["still"] is True                                             # still shown while the pointer rests
    assert seen["view_after"] == seen["view"] and seen["sent"] == []         # nothing written, nothing sent
    assert seen["focus_after"] == seen["focus"]                              # the focus where it was


def test_the_left_edge_peeks_the_bar_and_a_row_pressed_in_it_is_selected(tmp_path):
    """The bar over the centre with its rows; a row pressed in it is selected; out of it, gone; the pane unmoved."""
    # Catches: a peek that resizes the terminal or moves the centre, writes the view, sends a command or takes the
    # focus; a bar drawn under the terminal; a press inside that does not act; a peek that stays after the pointer left.
    async def body():
        async with window(tmp_path) as person:                               # every wing hidden
            page = person.page                                               # page 1
            key = await attach_guide(page)                                   # the guide's terminal
            seen = await one_edge(page, "left")                              # rested at the left edge
            seen["rows"] = await page.eval(ROWS_SHOWN)                       # the list laid out
            seen["press"] = await press_a_row(page, person, key)             # a row pressed inside
            return seen
    seen = asyncio.run(body())                                               # one run
    check_edge(seen, "left")                                                 # shown, nothing moved
    assert seen["rows"] == 8                                                 # the eight rows of the look, laid out
    press = seen["press"]                                                    # the press inside
    assert press["selected"] is True and press["still"] is True              # acted; still shown under the pointer
    assert press["gone"] is True and press["pane"] == seen["base"]["pane"]   # gone; the pane's box unmoved


def test_the_top_edge_opens_nothing_and_the_bottom_edge_peeks_the_key_menu(tmp_path):
    """The top edge, rested at: nothing opens (the top line's region is gone); the key menu at the bottom
    over the centre with nothing moved, gone once the pointer left."""
    # Catches: a peek left at the top edge with no region to show (an error thrown, or another region opened there), a
    # region drawn under the terminal, a peek that moves the centre or the terminal's size, or one that stays after the
    # pointer left.
    async def body():
        async with window(tmp_path) as person:                               # every wing hidden
            page = person.page                                               # page 1
            await attach_guide(page)                                         # the guide's terminal
            await move(page, 720, 450); await move(page, 720, 0)             # rest at the top edge
            out = {"top": await none_after_a_second(page)}                   # nothing peeked
            out["bottom"] = await one_edge(page, "bottom")                   # rested at the bottom edge
            out["bottom"]["text"] = await page.eval("document.getElementById('keymenu').innerText")
            await move(page, 720, 450)                                       # back to the middle
            out["bottom"]["gone"] = await gone(page, "bottom")               # gone
            out["bottom"]["pane"] = (await centre(page))["pane"]             # the pane's box
            return out
    out = asyncio.run(body())                                                # one run
    assert out["top"] == []                                                  # the top edge: nothing
    check_edge(out["bottom"], "bottom")                                      # shown, nothing moved
    assert out["bottom"]["gone"] is True and out["bottom"]["pane"] == out["bottom"]["base"]["pane"]  # gone, unmoved
    assert "f session alone" in out["bottom"]["text"]                        # the key menu as it is
