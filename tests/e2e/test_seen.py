"""«needs you» is what was not seen yet, in headless Chrome on the fake
app with the scene `strip`: the page's own report that its terminal is on screen is what makes a look. A click on the
row that asked a question shows its live terminal; about a second later the row reads «your turn», is
not orange, «1 needs you» goes, and the row keeps its place, while selected and after a click on another row (rows
never move). No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_seen.py [--shots DIR]
"""
import json                                                                  # a key in an expression
import time                                                                  # how long the look took

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import click_listed                                 # a real click on a listed row
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.strip import ASKS, MANY, ONE                         # the scene's rows

pytestmark = pytest.mark.browser                                             # collected only with --e2e
ROW = ("(k => {{ const r = window.__ade.state().rows.find((r) => r.key === k); "
       "const el = document.querySelector(`#sessions .row[data-key=\"${{k}}\"] .where .words`); "
       "return r && el && {{words: r.words, orange: r.orange, group: r.group, drawn: el.textContent, "
       "cls: el.className}}; }})({key})")                                    # the row as pushed and as drawn
LIVE = ("(k => { const t = window.__ade.state().terminal; return t.kind === 'attach' && t.alive && t.session === k; })"
        "(%r)")                                                              # a pty of that row
NEED = "document.querySelector('#sessions .label-need').textContent"         # «n need you», or nothing
ORDER = "window.__ade.state().rows.map((r) => r.key)"                        # the list's order, as pushed


def row(key: str) -> str:
    """The expression that reads the row `key`."""
    return ROW.format(key=json.dumps(key))                                   # its key quoted


async def checks(person, _app) -> dict:
    """Before, the look, the selection kept, the selection gone; what was seen at each."""
    page, seen = person.page, {}                                             # the page; what was found
    await unfolded(person)                                                   # the manager, the focus in the list
    await until(page, f"window.__ade.state().rows.length === 3 && {row(ASKS)}", 10.0)  # the three rows drawn
    seen["before"] = [await page.eval(row(ASKS)), await page.eval(NEED), await page.eval(ORDER)]
    began = time.monotonic()                                                 # the click
    await click_listed(person, ASKS)                                         # its live terminal
    seen["live"] = await until(page, LIVE % ASKS, 10.0)                      # attached, on screen
    seen["seen"] = await until(page, f"(r => r.group === 'done' && r)({row(ASKS)})", 10.0)  # calm: no words
    seen["took"] = time.monotonic() - began                                  # never under a second
    seen["kept"] = [await page.eval(NEED), await page.eval(ORDER)]           # while it is selected
    await person.shot("seen-01-looked-at")
    await click_listed(person, ONE)                                          # the person moves on
    seen["left"] = await until(page, f"(r => r.group === 'done' && r)({row(ASKS)})", 10.0)
    seen["after"] = await page.eval(ORDER)                                   # with «your turn»
    await person.shot("seen-02-left")
    return seen                                                              # for the assertions


def test_a_question_looked_at_for_a_second_is_no_longer_needs_you(tmp_path, request):
    """The look, through the page's own report of its terminal on screen; the place kept, then the group left."""
    seen = run_pair(tmp_path, request, ("strip",), checks)                   # one run
    print(f"seen: {json.dumps(seen)}")                                       # every value, before any is judged
    # Catches: a question that stays «needs you» for days although its terminal was looked at.
    assert seen["before"] == [{"words": "needs you", "orange": True, "group": "needs_you", "drawn": "needs you",
                               "cls": "words orange"}, "1 needs you", [ASKS, MANY, ONE]]
    assert seen["live"] and seen["seen"] == {"words": "", "orange": False, "group": "done",
                                             "drawn": "", "cls": "words"}  # calm at once: at rest, no words
    assert seen["took"] >= 1.0                                               # a look lasts a second at least
    # Catches: the row jumping under the pointer while the person is on it.
    assert seen["kept"] == ["", [ASKS, MANY, ONE]]                           # no «need you»; the same place
    # Catches: a seen question that moves once the selection leaves it (rows never move).
    assert seen["left"]["group"] == "done" and seen["after"] == [ASKS, MANY, ONE]  # by the first start, as before
