"""`w` says why, in headless Chrome on the
fake app's default fixture, where no row is orange: `w` from the list writes the backend's refusal on the key menu's
message line (`next-waiting: no session needs you`), selects nothing, opens nothing and sends nothing else. No
session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_w_says_why.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import SENT, settle                                 # every command sent; a pause
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SAID = "(document.querySelector('#keymenu .said') || {}).textContent"        # the message line, shown or not
WORDS = "next-waiting: no session needs you"                                 # the backend's words, named once


async def checks(person, _app) -> dict:
    """`w` once from the list; what the page then says and shows, and what it sent."""
    page, seen = person.page, {}                                             # the page; what was found
    await unfolded(person)                                                   # the manager, the focus in the list
    seen["need_you"] = await page.eval("window.__ade.state().need_you")      # nobody orange on the default fixture
    await page.eval(SENT)                                                    # every command from now on
    await person.key("w")                                                    # the key, from the list
    try:
        seen["said"] = await until(page, f"({SAID}) === {json.dumps(WORDS)} && ({SAID})", 5.0)  # the reason
    except AssertionError:                                                   # never said
        seen["said"] = await page.eval(SAID)                                 # what the line holds instead
    await settle(0.5)                                                        # anything else would have come by now
    seen["sent"] = await page.eval("window.__sent.splice(0)")                # the one command
    seen["after"] = await page.eval("(() => { const s = window.__ade.state(); return [s.view.selected, "
                                    "s.terminal.kind, document.getElementById('pane').classList.contains('panel-open')]; })()")
    await person.shot("w-says-why")
    return seen


def test_w_with_nobody_waiting_says_why_and_selects_nothing(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, (), checks)                           # the default fixture
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    assert seen["need_you"] == 0                                             # the case: nobody orange
    # Catches: `w` answered as a silent success (the key reads as broken), or the refusal drawn in the
    # page's own words instead of the backend's.
    assert seen["said"] == WORDS
    # Catches: a refusal that still moves the selection, opens a pty or a panel, or sends a second command.
    assert seen["sent"] == ["next-waiting"] and seen["after"] == [None, None, False]
