"""A click gives a live terminal, and the keys with it,
in headless Chrome on the fake app with the scene `pane`. A click on an asleep row wakes it and the focus goes to
the terminal; an arrow onto the same row opens nothing and the focus stays in the list; a click on an interactive row
opens nothing, shows its card, and the focus stays in the list; the letters `s`, `r`, `d`, `f` pressed between a click
and its answer send no command (they used to stop, restart, delete and fold). No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_pane_click.py [--shots DIR]
"""
import asyncio                                                               # pauses

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import CTRL                                               # modifier bits
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import (ASLEEP, ATTACHED, INTERACTIVE, PLAIN, SENT, attach_full, click_listed, facts,
                                 until_card)                                 # the scene's rows; the pane's facts
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
IN_TERM = "document.getElementById('term').contains(document.activeElement)"  # the keys go to the session
IN_LIST = "document.getElementById('sessions').contains(document.activeElement)"  # the key map applies
LIVE = ("(k => { const t = window.__ade.state().terminal; return t.kind === 'attach' && t.alive && t.session === k; })"
        "(%r)")                                                              # a pty of that row


async def wake(person, seen: dict) -> None:
    """A click on the asleep row: woken, the keys in the terminal."""
    page = person.page                                                       # the page
    await click_listed(person, ASLEEP)                                       # a click on its row
    await until(page, LIVE % ASLEEP, 10.0)                             # a pty of that row
    seen["wake"] = [await facts(page), await until(page, IN_TERM, 3.0)]      # the pane; the focus followed
    await person.shot("pane-click-01-woken")


async def arrow_onto(person, seen: dict) -> None:
    """Ctrl+Q, a click on the attached row's screen, back to the list, an arrow onto the asleep row: nothing opens."""
    page = person.page                                                       # the page
    await person.key("q", CTRL)                                              # the reserved chord: the list
    await until(page, IN_LIST)                                               # there
    await attach_full(person)                                                # the attached row, by a click
    await page.eval("document.getElementById('sessions').focus()")          # the list
    await person.key("ArrowDown")                                            # an arrow onto the asleep row
    card = await until_card(page, "asleep")                                  # its card
    await asyncio.sleep(1.5)                                                 # past the rest and a poll
    seen["arrow"] = [card, await facts(page), await page.eval(IN_LIST)]      # nothing opened; the list keeps the keys


async def elsewhere(person, seen: dict) -> None:
    """A click on the interactive row: its card, nothing opened, the focus in the list."""
    page = person.page                                                       # the page
    await click_listed(person, INTERACTIVE)                                  # a click
    card = await until_card(page, "elsewhere")                               # its card
    await asyncio.sleep(2.5)                                                 # past the wait for a pty
    seen["elsewhere"] = [card, await facts(page), await page.eval(IN_LIST)]  # the list keeps the keys
    await person.shot("pane-click-02-elsewhere")


async def letters(person, seen: dict) -> None:
    """A click on the slow row, then `s`, `r`, `d`, `f` at once: no command before the answer, then the terminal."""
    page = person.page                                                       # the page
    await page.eval(SENT)                                                    # every command sent, from here
    await page.eval("(window.__sent.length = 0, 1)")
    wings = await page.eval("window.__ade.state().view.wings.length")        # shown now
    await click_listed(person, PLAIN[0])                                     # its attach takes 1.5 s
    for key in "srdf":                                                       # stop, restart, delete, fold
        await page.key(key, 0, key)                                          # pressed in the list meanwhile
    await until(page, LIVE % PLAIN[0], 10.0)                           # answered, attached
    seen["letters"] = {"sent": await page.eval("window.__sent"), "focus": await until(page, IN_TERM, 3.0),
                       "wings": [wings, await page.eval("window.__ade.state().view.wings.length")],
                       "said": await page.eval("document.querySelector('#keymenu .said').textContent")}


async def checks(person, app) -> dict:
    """The four cases, in a person's order."""
    seen = {}                                                                # what was found
    await unfolded(person)                                                   # the manager, the focus in the list
    await wake(person, seen)
    await arrow_onto(person, seen)
    await elsewhere(person, seen)
    await letters(person, seen)
    return seen                                                              # for the assertions


def test_a_click_gives_a_live_terminal_and_the_keys_with_it(tmp_path, request):
    """Wake by a click, an arrow that opens nothing, an interactive row, letters during a click's answer."""
    seen = run_pair(tmp_path, request, ("pane",), checks)                    # one run
    # Catches: a click on a session that is not running giving a card, or the keys left in the list.
    pane, focused = seen["wake"]                                             # the woken row
    assert (pane["kind"], pane["session"], pane["card"], pane["term"]) == ("attach", ASLEEP, None, "block")
    assert focused is True
    # Catches: an arrow onto a session that is not running restarting it (passing over a row never attaches).
    card, after, in_list = seen["arrow"]                                     # the asleep row passed over
    assert card["card"] == after["card"] == "asleep" and after["kind"] is None and in_list is True
    # Catches: an interactive row attached, or the keys moved to a widget that is not on screen.
    card, after, in_list = seen["elsewhere"]                                 # the interactive row
    assert card["card"] == after["card"] == "elsewhere" and after["kind"] is None and in_list is True
    # Catches: letters typed after a click run the list's commands (stop, restart, delete, fold).
    assert seen["letters"]["sent"] == ["select"] and seen["letters"]["focus"] is True  # only the click's own
    assert seen["letters"]["wings"][0] == seen["letters"]["wings"][1] == 2 and "stop" not in seen["letters"]["said"]
    # (both wings: there is no top line's)
