"""«Seen» under a card, in headless Chrome on the fake app with the scene `loader`: while «Attaching…» covers the
pane's open pty the page reports its terminal NOT on screen (whether the widget keeps its box under the card or not),
and a question under that card is not marked as looked at; once the card goes the page reports it on screen and the
question is marked.

The page's reports are read from the frames it sends on its terminal socket, recorded by a script that runs before
the page's own (no product change). No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_on_screen_card.py
"""
import asyncio                                                               # pauses
import json                                                                  # every value, printed
import time                                                                  # the reload's deadline

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.test_loader_page import CARD, ORANGE                          # the card as pushed; «needs you»
from tests.e2e.test_review_page import TERM_OPEN                            # back, its terminal socket open
from tests.e2e.test_window import click_row, until                           # a row's click; a page condition
from tests.fakes.scenes.loader import ASKS                                   # the question held behind the loader

pytestmark = pytest.mark.browser                                             # collected only with --e2e
# the page's sockets kept, and every `on_screen` report its terminal socket sends, from the document's start
RECORD = ("(() => { const W = window.WebSocket; window.__sockets = []; window.__onScreen = []; "
          "window.WebSocket = class extends W { constructor(...a) { super(...a); window.__sockets.push(this); } "
          "send(data) { if (typeof data === 'string' && this.url.endsWith('/term')) { const f = JSON.parse(data); "
          "if (f.type === 'on_screen') window.__onScreen.push(f.value); } return super.send(data); } }; })()")
LAST = "(r => r.length ? r[r.length - 1] : null)(window.__onScreen)"          # the last report, or none yet


async def reload_recording(page) -> None:
    """Reload the page with `RECORD` run before its own scripts; back once drawn with its terminal socket open."""
    await page.send("Page.addScriptToEvaluateOnNewDocument", {"source": RECORD})  # every new document
    await page.send("Page.reload")                                           # the page again
    end = time.monotonic() + 20                                              # bounded
    while time.monotonic() < end:                                            # until it is back
        try:
            if await page.eval(TERM_OPEN):                                   # drawn, its terminal socket open
                return                                                       # back
        except RuntimeError:                                                 # the old document is going
            pass                                                             # asked again
        await asyncio.sleep(0.2)                                             # a pause
    raise AssertionError("the page did not come back with its terminal socket")  # a failure, not a hang


async def checks(person, _app) -> dict:
    """`ASKS` clicked: the reports and the question under the card, then after it."""
    page, seen = person.page, {}                                             # the page; what was found
    await reload_recording(page)                                             # its reports kept from the start
    await unfolded(person)                                                   # the manager, the focus in the list
    seen["before"] = await page.eval(ORANGE)                                 # «needs you»
    await click_row(person, ASKS)                                            # attached at once, its bytes held
    await until(page, f"{CARD} === 'attaching'", 10.0)                       # the loader over the open pty
    await asyncio.sleep(0.5)                                                 # past the refit's report
    samples = []                                                             # (last report, orange, card)
    for _ in range(10):                                                      # 2.5 s, more than SEEN_AFTER_S and a poll
        samples.append([await page.eval(LAST), await page.eval(ORANGE), await page.eval(CARD)])  # sampled
        await asyncio.sleep(0.25)                                            # a pause
    seen["under"] = samples                                                  # what the page said meanwhile
    await until(page, f"{CARD} === null", 10.0)                              # the bound: the widget, blank
    seen["after"] = await until(page, f"{LAST} === true && 'reported'", 5.0)  # in sight again
    seen["looked"] = await until(page, f"({ORANGE}) === false && 'calm'", 10.0)  # then looked at
    return seen                                                              # for the assertions


def test_a_terminal_under_a_card_is_not_on_screen_and_its_question_not_seen(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("loader",), checks)                  # the two held attaches
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    under = [s for s in seen["under"] if s[2] == "attaching"]                # the samples with the card drawn
    # Catches: a terminal reported on screen while the card covers it (a box kept under the card, read as sight).
    assert under and all(last is False for last, _, _ in under), seen["under"]
    # Catches: a question marked as looked at while nobody could read it.
    assert seen["before"] is True and all(orange is True for _, orange, _ in under), seen["under"]
    # Catches: a terminal never reported in sight again, or its question never marked, once the card went.
    assert seen["after"] == "reported" and seen["looked"] == "calm", seen
