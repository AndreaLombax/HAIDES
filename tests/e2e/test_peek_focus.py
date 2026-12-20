"""The edge peek and the keyboard focus, and a region shown for real, on the fake app with the scene
`whole`, the guide's row attached: the focus the list asked for while the bar was hidden is not taken because the bar
is peeked; a region the page shows for real loses the peek's class and is in the flow again (the key menu by its own
`f session alone`, the bar under the page's narrow rule when the window widens); in a window narrower than that rule the
left edge peeks the bar. No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_peek_focus.py
"""
import asyncio                                                               # the browser and the app's process

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import CTRL                                               # a modifier bit
from tests.e2e.pane_page import command                                      # a page's command
from tests.e2e.peek_page import attach_guide, focus, move, peeked, settled, window  # the shared parts of the peek's checks
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
IN_FLOW = """(id => { const e = document.getElementById(id); return !e.hidden && !e.classList.contains('peek')
  && getComputedStyle(e).position === 'static'; })"""                         # shown for real, in the grid
ENTRY = """(text => { const e = [...document.querySelectorAll('#keymenu .key')].find((k) => k.innerText.trim() === text);
  const r = e.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })"""  # a menu entry


async def pending_focus(person) -> dict:
    """The key menu's wing shown, the bar hidden (there is no top line's wing; this is the manager with
    no bar); ctrl+q in the terminal (the list asks for the focus while the bar is hidden); the bar peeked; a push
    forced: where the focus is after it."""
    page, seen = person.page, {}                                             # page 1; what was found
    await command(page, "wing", {"wing": "menu", "shown": True})             # the menu's wing shown
    await until(page, "!document.getElementById('keymenu').hidden")          # drawn
    await person.click_cell(2, 2)                                            # into the terminal
    seen["before"] = await until(page, "document.getElementById('term').contains(document.activeElement) "
                                       "&& document.activeElement.className")  # the terminal's field
    await person.key("q", CTRL)                                              # the reserved chord, in the terminal
    await asyncio.sleep(0.5)                                                 # its `unfold` answered (nothing changes)
    await move(page, 720, 450); await move(page, 0, 450)                     # rest at the left edge
    seen["peeked"] = await peeked(page, "left")                              # the bar peeked
    shown = await page.eval("window.__ade.state().view.branch_shown")        # the branch beside Files
    await command(page, "toggle-branch")                                     # a push forced
    await until(page, f"window.__ade.state().view.branch_shown === {str(not shown).lower()}")  # arrived
    await asyncio.sleep(0.5)                                                 # every module drew it
    seen["after"] = await focus(page)                                        # the focus now
    seen["in_term"] = await page.eval("document.getElementById('term').contains(document.activeElement)")
    await command(page, "wing", {"wing": "menu", "shown": False})            # back to every wing hidden
    await move(page, 720, 450)                                               # out of the peek
    await until(page, "!document.getElementById('bar').classList.contains('peek')")  # gone
    return seen                                                              # for the assertions


def test_the_focus_the_list_asked_for_is_not_taken_by_a_peeked_bar(tmp_path):
    """ctrl+q with the menu's wing shown asks the list for the focus while the bar is hidden; the bar peeked and a
    push later, the terminal's field still holds the focus."""
    # Catches: the pending list focus retried while the bar is only peeked: the focus would jump from the terminal
    # to the list and the next letter would run the key map instead of reaching the session.
    async def body():
        async with window(tmp_path) as person:                               # every wing hidden
            await attach_guide(person.page)                                  # the guide's terminal
            return await pending_focus(person)                               # the checks
    seen = asyncio.run(body())                                               # one run
    assert seen["before"] == "xterm-helper-textarea" and seen["peeked"] is True  # in the terminal; peeked
    assert seen["after"] == "xterm-helper-textarea" and seen["in_term"] is True  # still there after the push


async def shown_for_real(person) -> dict:
    """The key menu peeked and its `f session alone` pressed; the bar peeked under the narrow rule and the window
    widened."""
    page, seen = person.page, {}                                             # page 1; what was found
    await move(page, 720, 450); await move(page, 720, 899)                   # rest at the bottom edge
    seen["menu_peeked"] = await peeked(page, "bottom")                       # the key menu peeked
    await settled(page, "bottom")                                            # its slide in ended: the entry in place
    x, y = await page.eval(f"{ENTRY}('f session alone')")                    # its entry, in the peek
    await move(page, x, y)                                                   # the pointer into the peek
    await (await person.front()).mouse(x, y)                                 # pressed: `fold`, both wings back
    seen["menu_in_flow"] = await until(page, f"{IN_FLOW}('keymenu')")        # shown for real, the class gone
    await command(page, "wing", {"wing": "menu", "shown": False})            # the bar alone in the view
    await move(page, 720, 450)                                               # in the middle
    await page.viewport(680, 800)                                            # narrower than the bar's rule (700)
    seen["narrow_hidden"] = await until(page, "document.getElementById('bar').hidden && "
                                              "window.__ade.state().view.wings.includes('bar')")  # the page's own rule
    await move(page, 340, 400); await move(page, 0, 400)                     # rest at the left edge
    seen["narrow_peeked"] = await peeked(page, "left")                       # the bar peeked, narrow
    await page.viewport(1440, 900)                                           # the window widened
    seen["bar_in_flow"] = await until(page, f"{IN_FLOW}('bar')")             # shown for real, the class gone
    return seen                                                              # for the assertions


def test_a_region_shown_for_real_ends_its_peek_and_a_narrow_window_peeks_the_bar(tmp_path):
    """`f session alone` pressed in the peeked key menu shows it for real: the class goes and it is in the flow. In a
    window narrower than the bar's rule the left edge peeks the bar; widened, the bar is shown and the class goes."""
    # Catches: a region shown for real still drawn out of the flow (over the centre, the grid never making room for
    # it), a peek closed only by a push (the narrow rule and a resize never pass the page's render), or no peek for a
    # bar the page itself hid.
    async def body():
        async with window(tmp_path) as person:                               # every wing hidden
            await attach_guide(person.page)                                  # the guide's terminal
            return await shown_for_real(person)                              # the checks
    seen = asyncio.run(body())                                               # one run
    assert seen["menu_peeked"] is True and seen["menu_in_flow"] is True      # peeked, then shown for real
    assert seen["narrow_hidden"] is True and seen["narrow_peeked"] is True   # hidden by the page; peeked
    assert seen["bar_in_flow"] is True                                       # widened: shown, the class gone
