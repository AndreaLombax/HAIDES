"""The wake on the page: headless Chrome on the fake app with the scene `recorded`. A real click on a
lost background row shows «Waking it…» with the spinner while its resume is held, then (once `GO` lets the resume go)
its row is listed again under its own key and attached by the rule; a click on the lost row of a plain terminal
wakes it as a background row of its conversation, and the selection follows it there (↵, the same `select … open`,
is checked on the fakes: `tests/usecases/test_wake_recorded.py`). No session is started: the scene's `claude` lists
what a resume would give.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_recorded_wake_page.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, until_card                          # a command; a card as drawn
from tests.e2e.test_window import click_row, until                           # a row's click; a page condition
from tests.fakes.scenes.recorded import GO, LOST_BG, LOST_I, WOKEN_I         # the scene's rows

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SPIN = ("getComputedStyle(document.querySelector('.pane-card-title'), '::before').content")  # the spinner's glyph
ATTACHED = "(t => t.kind === 'attach' && t.alive && !t.card && t.session === {key})(window.__ade.state().terminal)"


async def checks(person, _app) -> dict:
    """A click on the lost background row, then on the lost row of a plain terminal; each held, then let go."""
    page, seen = person.page, {}                                             # the page; what was found
    await unfolded(person)                                                   # the manager, the focus in the list
    await until(page, "window.__ade.state().rows.filter((r) => r.recorded).length === 2", 15.0)  # both drawn
    await click_row(person, LOST_BG)                                         # a real click on the row
    seen["waking"] = await until_card(page, "waking")                        # held: the card as drawn
    seen["spinner"] = await page.eval(SPIN)                                  # the sheet's spinner, as for attaching
    await person.shot("recorded-03-waking")
    await command(page, "restart", {"session": GO})                          # the resume may go
    await until(page, ATTACHED.format(key=json.dumps(LOST_BG)), 15.0)        # listed again, attached by the rule
    seen["bg"] = await page.eval("(() => { const s = window.__ade.state(); return {selected: s.view.selected, "
                                 "recorded: s.rows.filter((r) => r.recorded).map((r) => r.key)}; })()")
    await click_row(person, LOST_I)                                          # a real click on the other lost row
    seen["waking_i"] = await until_card(page, "waking")                      # held
    await command(page, "restart", {"session": GO})                          # let go
    await until(page, ATTACHED.format(key=json.dumps(WOKEN_I)), 15.0)        # followed, attached
    seen["i"] = await page.eval("(() => { const s = window.__ade.state(); return {selected: s.view.selected, "
                                "recorded: s.rows.filter((r) => r.recorded).map((r) => r.key)}; })()")
    await person.shot("recorded-04-woken")
    return seen                                                              # for the assertions


def test_a_click_or_enter_wakes_a_lost_session_and_attaches_it_by_the_rule(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("recorded",), checks)                # the scene
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: a click that does not wake a lost session, or wakes it with no word on the pane while it runs.
    assert (seen["waking"]["card"], seen["waking"]["words"], seen["waking"]["kind"]) == ("waking", "Waking it…", None)
    assert seen["spinner"] in ('"◐"', '"◓"', '"◑"', '"◒"')                    # the spinner of `attaching`
    # Catches: the woken row left asleep beside its listed row, or the selection left on a key nobody lists.
    assert seen["bg"] == {"selected": LOST_BG, "recorded": [LOST_I]}
    assert seen["waking_i"]["card"] == "waking"
    assert seen["i"] == {"selected": WOKEN_I, "recorded": []}
