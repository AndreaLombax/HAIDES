"""When the edge peek opens nothing, on the fake app with the scene `whole`, the guide's row attached:
with the region shown; with the setting `off`; when the pointer only crosses the zone; when it
leaves the window through the edge; with a button held; at a second edge while a peek is shown and the pointer is in
it. Once the pointer has left the first peek for another edge, the first closes and the second opens. With a panel
open the left edge DOES open (the list over the panel, from which a row is pressed); the lower and the right edges over
a panel are `test_peek_over_panel.py`'s. No session is started. «Nothing opens» is looked at again after one second; a crossing the machine made as long as a rest (the page's
own listener says how long it saw the pointer in the zone) is tried again, a bounded number of times.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_peek_none.py
"""
import asyncio                                                               # the browser and the app's process

import pytest                                                                # the `browser` marker

from tests.e2e.pane_page import command                                      # a page's command
from tests.e2e.peek_page import (attach_guide, gone, move, none_after_a_second, peeked, time_in_zone,  # the shared
                                 watch_zone, window)                         # parts of the peek's checks
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
REST_MS = 300                                                                # js/peek: a rest this long opens
TRIES = 5                                                                    # crossings tried at most
AT_LEFT = lambda x, y: x < 2                                                 # the left edge's zone (js/peek)


async def rested_left(page) -> list:
    """From the middle, rest at the left edge: the regions peeked a second later."""
    await move(page, 720, 450)                                               # in the middle
    await move(page, 0, 450)                                                 # at the edge, resting
    return await none_after_a_second(page)                                   # looked at again after 1 s


async def crossings(page) -> dict:
    """The pointer crosses the zone, then leaves the window by it: each, while the page saw the pointer in the zone
    for less than a rest, opens nothing; a crossing the machine made slower is tried again."""
    seen = {"cross": None, "leave": None}                                    # the regions peeked after each
    await watch_zone(page)                                                   # the page's own record
    for _ in range(TRIES):                                                   # bounded
        await move(page, 720, 450); await move(page, 1, 450); await move(page, 720, 450)  # across, no wait
        if await time_in_zone(page, AT_LEFT) < REST_MS - 50:                 # seen in the zone less than a rest
            seen["cross"] = await none_after_a_second(page); break           # judged
        await none_after_a_second(page)                                      # inconclusive: settle, try again
    for _ in range(TRIES):                                                   # bounded
        await move(page, 720, 450); await move(page, 1, 450); await move(page, -1, 450)  # out through the edge
        if await time_in_zone(page, AT_LEFT) < REST_MS - 50:                 # seen in the zone less than a rest
            seen["leave"] = await none_after_a_second(page); break           # judged
        await move(page, 720, 450); await none_after_a_second(page)          # inconclusive: settle, try again
    await move(page, 720, 450)                                               # back in the window
    return seen                                                              # for the assertions


async def held(page) -> list:
    """A button pressed in the terminal and held while the pointer reaches the left edge and rests there."""
    await move(page, 720, 450)                                               # over the terminal
    await page.send("Input.dispatchMouseEvent", {"type": "mousePressed", "x": 720, "y": 450, "button": "left",
                                                 "buttons": 1, "clickCount": 1})  # pressed: a selection starts
    await move(page, 300, 450, buttons=1)                                    # dragged
    await move(page, 0, 450, buttons=1)                                      # to the edge, held, resting
    peeked_then = await none_after_a_second(page)                            # looked at after 1 s
    await page.send("Input.dispatchMouseEvent", {"type": "mouseReleased", "x": 0, "y": 450, "button": "left",
                                                 "buttons": 0, "clickCount": 1})  # released
    await move(page, 720, 450)                                               # away
    return peeked_then                                                       # for the assertions


async def none_cases(person) -> dict:
    """Every case of «nothing opens», in one window, each put back after it."""
    page, seen = person.page, {}                                             # page 1; what was found
    await attach_guide(page)                                                 # the guide's terminal
    await command(page, "wing", {"wing": "bar", "shown": True})              # the bar shown
    await until(page, "!document.getElementById('bar').hidden")              # drawn
    seen["bar_shown"] = await rested_left(page)                              # a shown region has no peek
    await command(page, "wing", {"wing": "bar", "shown": False})             # hidden again
    await until(page, "document.getElementById('bar').hidden")
    await command(page, "edge-peek", {"value": "off"})                       # the setting off
    await until(page, "window.__ade.state().settings.values.edge_peek === 'off'")
    seen["off"] = await rested_left(page)                                    # none while off
    await command(page, "edge-peek", {"value": "on"})                        # on again
    await until(page, "window.__ade.state().settings.values.edge_peek === 'on'")
    await page.eval("(() => { document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'settings'})); return 1; })()")
    await until(page, "document.getElementById('pane').classList.contains('panel-open')")  # a panel takes the centre
    seen["panel"] = await rested_left(page)                                  # the list over an open panel
    await move(page, 720, 450); await gone(page, "left")                     # out of it: gone, before the next case
    await person.key("Escape")                                               # the panel's own Esc
    await until(page, "!document.getElementById('pane').classList.contains('panel-open')")
    seen.update(await crossings(page))                                       # only crossing; leaving the window
    seen["held"] = await held(page)                                          # a button held
    return seen                                                              # for the assertions


def test_nothing_opens_when_it_must_not(tmp_path):
    """A shown bar, the setting off, a crossing, a pointer that leaves the window, a button held: nothing; a panel
    open: the left edge shows the list over it."""
    # Catches: a peek of a region already shown, a peek with the setting off, a peek opened by a pointer passing by or
    # leaving the window, or by a drag (a selection in the terminal reaching an edge); the list out of reach while a
    # panel is open.
    async def body():
        async with window(tmp_path) as person:                               # every wing hidden
            return await none_cases(person)                                  # the checks
    seen = asyncio.run(body())                                               # one run
    for case in ("bar_shown", "off", "held"):                                # each case
        assert seen[case] == [], case                                        # nothing peeked
    assert seen["panel"] == ["bar"]                                          # the list, over the open panel
    assert seen["cross"] == [] and seen["leave"] == []                       # judged, and nothing peeked


async def second_edge(person) -> dict:
    """The bar peeked; the pointer at the bottom edge inside it: nothing more; then the bottom edge outside it (the
    top edge opens nothing)."""
    page, seen = person.page, {}                                             # page 1; what was found
    await attach_guide(page)                                                 # the guide's terminal
    await move(page, 720, 450); await move(page, 0, 450)                     # rest at the left edge
    seen["bar"] = await peeked(page, "left")                                 # the bar peeked
    await move(page, 100, 450); await move(page, 100, 899)                   # the bottom edge, inside the bar's peek
    seen["inside"] = await none_after_a_second(page)                         # only the bar
    await move(page, 720, 899)                                               # the bottom edge, out of the bar's peek
    seen["bar_gone"] = await gone(page, "left")                              # the first closes
    seen["top"] = await peeked(page, "bottom")                               # the second opens
    seen["after"] = await page.eval("[...document.querySelectorAll('.peek')].map((e) => e.id)")  # one at a time
    return seen                                                              # for the assertions


def test_one_peek_at_a_time_and_the_next_edge_once_the_first_is_left(tmp_path):
    """While the pointer is in the bar's peek the key menu does not open; once it left for the bottom edge, the bar
    closes and the key menu opens."""
    # Catches: two peeks at once (the key menu opening over the bar's peek at the bottom-left), or a first peek that
    # keeps the next edge from opening after the pointer left it.
    async def body():
        async with window(tmp_path) as person:                               # every wing hidden
            return await second_edge(person)                                 # the checks
    seen = asyncio.run(body())                                               # one run
    assert seen["bar"] is True and seen["inside"] == ["bar"]                 # only the bar, the key menu not
    assert seen["bar_gone"] is True and seen["top"] is True and seen["after"] == ["keymenu"]  # then the next edge
