"""The edge peeks start under the window's top bar, in headless Chrome on the fake app with the scene `whole` at
1440×900 and a stand-in host window with every call (`topbar_page`). With the left peek open (folded, then the session
alone) and with the right peek open (the file a fold put away): the mark and every control of the bar's right group
are topmost at their middle, the peek's top is the bar's bottom, and the peeked list's first row stands where it
stands when the list is shown. A pointer resting at the left edge beside the bar opens nothing. No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_topbar_peek.py [--shots DIR]
"""
import asyncio                                                               # the run
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.peek_page import (attach_guide, gone, move, none_after_a_second, peeked, settled,  # the peeks
                                 window)                                     # the app and the page
from tests.e2e.test_peek_file import open_then_fold                          # a file put away
from tests.e2e.topbar_page import alone, bar, folded, leave, manager, with_host  # the bar as drawn

pytestmark = pytest.mark.browser                                             # collected only with --e2e
REGION = """(id => { const r = document.getElementById(id).getBoundingClientRect(),
  s = document.getElementById('sessions').getBoundingClientRect(); return {top: r.top, first: s.top}; })"""


async def open_left(page) -> dict:
    """The pointer rests at the left edge under the bar: the list peeks; the bar and the peek then."""
    await move(page, 720, 450); await move(page, 0, 450)                     # rest at the left edge
    await peeked(page, "left")                                               # shown
    await settled(page, "left")                                              # in place
    out = {"bar": await bar(page), "peek": await page.eval(f"{REGION}('bar')")}  # read together
    await move(page, 720, 450)                                               # away
    await gone(page, "left")                                                 # closed
    return out                                                               # for the assertions


async def checks(person) -> dict:
    """The shown list's first row; the left peek folded and alone; beside the bar; the right peek."""
    page, seen = person.page, {}                                             # the page; what was found
    await with_host(page, "all")                                             # every call of the host window
    await page.viewport(1440, 900)                                           # the drawn window's size
    await attach_guide(page)                                                 # the guide's terminal
    await manager(page)                                                      # the list shown
    seen["shown"] = await page.eval(f"{REGION}('bar')")                      # its first row
    await folded(page)                                                       # folded
    seen["folded"] = await open_left(page)                                   # the list peeks
    await person.shot("topbar-peek-left-folded")
    await leave(person)                                                      # the panel closed
    await alone(page)                                                        # the session alone
    seen["alone"] = await open_left(page)                                    # the list peeks
    await move(page, 720, 450); await move(page, 0, 12)                      # rest at the left edge, beside the bar
    seen["beside"] = await none_after_a_second(page)                         # nothing opens
    await move(page, 720, 450)                                               # away
    await manager(page)                                                      # the list shown
    await open_then_fold(page)                                               # a file put away; the session alone
    await move(page, 720, 450); await move(page, 1439, 450)                  # rest at the right edge
    await peeked(page, "right")                                              # shown
    await settled(page, "right")                                             # in place
    seen["right"] = {"bar": await bar(page), "peek": await page.eval(f"{REGION}('filepane')")}  # read together
    await person.shot("topbar-peek-right")
    return seen                                                              # for the assertions


def test_the_peeks_start_under_the_bar(tmp_path):
    """One run, every value read, then judged."""
    async def body():
        async with window(tmp_path) as person:                               # every wing hidden as it starts
            return await checks(person)
    seen = asyncio.run(body())                                               # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    for case in ("folded", "alone", "right"):                                # each peek
        b, peek = seen[case]["bar"], seen[case]["peek"]                      # the bar and the peek then
        # Catches: a peek drawn over the bar: the mark or a control of its group covered.
        assert b["mark_ctl"]["top"] is True and all(c["top"] for c in b["controls"]), (case, b)
        assert peek["top"] == b["bar"][1] + b["bar"][3], (case, peek, b["bar"])  # from the bar's bottom
    for case in ("folded", "alone"):                                         # the list's peek
        # Catches: a peeked list whose rows stand elsewhere than when it is shown.
        assert seen[case]["peek"]["first"] == seen["shown"]["first"], (case, seen[case]["peek"], seen["shown"])
    # Catches: a peek opened by a pointer beside the bar (it would slide in under the pointer's band and close again).
    assert seen["beside"] == []
