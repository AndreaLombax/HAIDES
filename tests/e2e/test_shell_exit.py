"""A shell that ends by itself, on the fake app with the scenes `shell` and `shell_ends` in
headless Chrome at 1440×900: the stand-in ends at its fourth typed byte, as a person's shell does at `exit`. The
drawer must not close with the focus landing nowhere, where the next keys would be the
list's (the key map), not the session's. No session and no shell of the person is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_shell_exit.py [--shots DIR]
"""
import asyncio                                                               # a wait on the clock

import pytest                                                                # the `browser` marker

from ade.usecases.shell import ENDED_AT_ONCE_S                               # an end sooner than this is «at once»
from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome
from tests.e2e.shell_page import DRAWN, IN_TERM, RUNNING, attached, toggled, typed  # the drawer's helpers
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
ONE = "00000002"                                                             # a running row of the default fixture
SESSION = "window.__ade.screen()"                                            # the session's screen
PANEL = "document.getElementById('panel').hidden"                            # no panel is open


async def exit_checks(person, app) -> dict:
    """The shell typed into until it ends; where the focus is then; where the next keys go."""
    page, seen = person.page, {}                                             # page 1; what was found
    await attached(person, ONE)                                              # the session, its terminal live
    await toggled(person, True)                                              # the drawer, the focus in it
    await asyncio.sleep(ENDED_AT_ONCE_S + 0.2)                               # an end after this is not «at once»
    await typed(person, "exit")                                              # four bytes: the stand-in ends
    await until(page, f"!({DRAWN}) && !{RUNNING}")                           # the drawer closed by the shell's end
    seen["note"] = await page.eval("window.__ade.state().shell.note")        # nothing to say of an ordinary end
    seen["focus"] = await page.eval(f"new Promise((done) => setTimeout(() => done({IN_TERM}), 300))")  # settled
    view = await page.eval("window.__ade.state().view")                      # before the keys
    await person.type("next")                                                # `n` is the map's new-session key
    await asyncio.sleep(0.5)                                                 # a command would have answered
    seen["session"] = await page.eval(f"{SESSION}.includes('next')")         # echoed by the session's stand-in
    seen["panel"] = await page.eval(PANEL)                                   # no panel opened by `n`
    seen["view"] = view == await page.eval("window.__ade.state().view")      # no command ran
    return seen


def test_a_shell_that_ends_gives_the_keys_back_to_the_session(tmp_path, request):
    """After the shell's own end the drawer closes and the focus is in the session's terminal: the next keys are
    typed into the session and run nothing of the key map."""
    seen = run_pair(tmp_path, request, ("shell", "shell_ends"), exit_checks)  # the scenes' checks
    assert seen["note"] is None                                              # catches an ordinary end said as a failure
    assert seen["focus"] is True                                             # catches a focus left on the page's body
    # catches the keys after an `exit` read by the key map (n: the new-session panel; s, d: a stop, a hide)
    assert seen["session"] is True and seen["panel"] is True and seen["view"] is True
