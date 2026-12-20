"""«Rows never move» on the page, in headless Chrome on the
fake app with the scene `waits`: the row `FLIP`, calm and listed under the calm row `NEW`, turns orange and then calm
again, and is listed newer at each restart; its row stays where it was drawn, within half a pixel. No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_rows_never_move.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command                                      # a command from the page
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.waits import FLIP, NEW                               # the scene's rows

pytestmark = pytest.mark.browser                                             # collected only with --e2e
PLACE = ("(k => { const e = document.querySelector(`#sessions .row[data-key=\"${k}\"]`); if (!e) return null; "
         "const w = e.querySelector('.words'); return {y: e.getBoundingClientRect().top, words: w.textContent, "
         "orange: w.classList.contains('orange')}; })(%s)" % json.dumps(FLIP))  # FLIP's row as drawn
ORDER = "[...document.querySelectorAll('#sessions .row')].map((e) => e.dataset.key)"  # the drawn order


async def checks(person, _app) -> dict:
    """FLIP calm, then orange, then calm again; its row's place and the drawn order at each."""
    page, seen = person.page, {}                                             # the page; what was found
    await unfolded(person)                                                   # the manager, nothing selected
    seen["calm"] = await until(page, f"(p => p && p.words === '' && !p.orange && p)({PLACE})", 10.0)  # at rest
    seen["order"] = await page.eval(ORDER)                                   # NEW above FLIP
    assert (await command(page, "restart", {"session": FLIP}))["ok"]          # it needs approval now, listed newer
    seen["orange"] = await until(page, f"(p => p && p.orange && p)({PLACE})", 10.0)
    await person.shot("rows-never-move-01-orange")
    assert (await command(page, "restart", {"session": FLIP}))["ok"]          # the person's turn, listed newer still
    seen["calm_again"] = await until(page, f"(p => p && !p.orange && p)({PLACE})", 10.0)
    seen["order_after"] = await page.eval(ORDER)                             # as drawn at the end
    return seen                                                              # for the assertions


def test_a_row_that_turns_orange_then_calm_keeps_its_place(tmp_path, request):
    """FLIP's `y` at each of its three states, and the list's order before and after."""
    seen = run_pair(tmp_path, request, ("waits",), checks)                   # one run
    print(f"seen: {json.dumps(seen)}")                                       # every value, before any is judged
    assert seen["order"].index(FLIP) == seen["order"].index(NEW) + 1          # listed right under a calm row
    # Catches: a row that jumps to the top when it needs you (the order by group), or when a restart lists it newer.
    assert abs(seen["orange"]["y"] - seen["calm"]["y"]) <= 0.5 and abs(seen["calm_again"]["y"] - seen["calm"]["y"]) <= 0.5
    assert seen["order_after"] == seen["order"]                              # nothing else moved either
