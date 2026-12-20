"""Twelve clicks at a person's pace (a slow watcher and a push together), in
headless Chrome on the fake app with the scene `crowd` (eleven rows; each selection's watcher takes 1.5 s to
start). Twelve real clicks 400 ms apart alternate two background rows: each selection is shown in the page, in the
pushed state and as the inverse row, before the next click, and none is lost. On 20 Nov three of twelve such clicks
had not taken effect 400 ms later (the loop was blocked by the watcher's start, and the page rebuilt the rows under
the pointer at every push). No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_crowd_clicks.py [--shots DIR]
"""
import asyncio                                                               # the clicks' pace
import json                                                                  # values written into page scripts
import time                                                                  # the pace, measured

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import press, release, row_centre, show_row        # the list's rows, a pointer apart

pytestmark = pytest.mark.browser                                             # collected only with --e2e
ROWS = (f"{0xc0 + 6:08x}", f"{0xc0 + 9:08x}")                                # `relay` (running) and `quill` (asleep)
CLICKS, PACE_S = 12, 0.4                                                     # twelve clicks, 400 ms apart
SHOWN = ("(k => window.__ade.state().view.selected === k && "
         "(document.querySelector('#sessions .row.selected') || {dataset: {}}).dataset.key === k)(%s)")  # drawn


async def clicks(person, app) -> dict:
    """Twelve clicks; for each, the milliseconds until its selection was shown, or None if it never was before the
    next click."""
    page = person.page                                                       # the page
    await unfolded(person)                                                   # the manager, at 1440×900
    shown: list = []                                                         # one value per click
    for n in range(CLICKS):                                                  # alternating the two rows
        key = ROWS[n % 2]                                                    # this click's row
        await show_row(page, key)                                            # in view (the list may have moved)
        x, y = await row_centre(page, key)                                   # its middle, now
        began = time.monotonic()                                             # the click's instant
        await press(page, x, y)                                              # down …
        await release(page, x, y)                                            # … and up
        seen = None                                                          # not shown yet
        while time.monotonic() - began < PACE_S:                             # until the next click is due
            if await page.eval(SHOWN % json.dumps(key)):                     # selected and drawn
                seen = round((time.monotonic() - began) * 1000)              # after so many ms
                break                                                        # shown
            await asyncio.sleep(0.02)                                        # a little later
        shown.append(seen)                                                   # this click's outcome
        await asyncio.sleep(max(0.0, PACE_S - (time.monotonic() - began)))   # the next one 400 ms after this one
    await person.shot("crowd-clicks-end")
    return {"shown": shown}                                                  # for the assertions


def test_twelve_clicks_400_ms_apart_each_shown_before_the_next(tmp_path, request):
    """Each of twelve clicks shown before the next one; none lost."""
    seen = run_pair(tmp_path, request, ("crowd",), clicks)                   # one run
    print("SHOWN_MS", seen["shown"])                                         # what the check reads (-s)
    # Catches: a click not taken while the loop is blocked by a watcher's
    # start, or lost because a push rebuilt the row between the press and the release.
    assert len(seen["shown"]) == CLICKS and None not in seen["shown"], seen["shown"]
