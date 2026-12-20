"""Claude Code absent, too old, not logged in (the first-run words), in headless Chrome at 1440×900 on the
fake app with the scenes `no_claude`, `old_claude` and `no_login`: the bar's line is exactly the verdict's line, with no
«the list could not be read» before it and no hover; the pane's card says its title and lines exactly; the rows are
still drawn where the list reads; nothing of this in the default scene. Pictures, plain and with «Coloured labels», are
saved for a person to judge (`--shots look/fr/verdict`). No session is started; no `claude` is run.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_firstrun.py [--shots DIR]
"""
import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command                                      # a command as a click sends it
from tests.e2e.test_window import until                                      # a page condition
from tests.usecases.test_readiness import LINES                              # every word, written out once

pytestmark = pytest.mark.browser                                             # collected only with --e2e
PROBLEM = "document.querySelector('#sessions .problem')"                     # the bar's problem line
DRAWN = f"""(() => {{ const p = {PROBLEM}; const card = document.querySelector('.pane-card');
  return {{ line: p.hidden ? null : p.innerText, hover: p.getAttribute('title'), card: !card.hidden,
            title: card.querySelector('.pane-card-title').innerText, label: card.getAttribute('aria-label'),
            titleShown: !!card.querySelector('.pane-card-title').offsetParent,
            start: !!card.querySelector('.start-acts').offsetParent,
            lines: [...card.querySelectorAll('.pane-card-line')].map((e) => e.innerText),
            rows: document.querySelectorAll('#sessions .row').length }}; }})()"""  # what the person sees


def checks_of(kind: str, scene: str):
    """The checks of one scene: the bar and the card once the verdict is drawn, then the two pictures."""
    async def checks(person, app) -> dict:
        page = person.page                                                   # page 1
        await unfolded(person)                                               # the bar shown, 1440×900
        await until(page, f"{PROBLEM}.innerText === {LINES[kind][0]!r}")     # the verdict drawn
        seen = await page.eval(DRAWN)                                        # what the person sees
        await person.shot(f"{scene}-plain")                                  # for a person to judge
        await command(page, "colours", {"value": "coloured"})                # «Coloured labels» on
        await until(page, "window.__ade.state().settings.values.colours === 'coloured'")  # pushed
        await person.shot(f"{scene}-coloured")                               # for a person to judge
        seen["after"] = await page.eval(DRAWN)                               # the same words
        await command(page, "colours", {"value": "quiet"})                   # back as it was
        return seen                                                          # for the assertions
    return checks


@pytest.mark.parametrize("scene, kind, listed", [("no_claude", "claude-absent", False),
                                                 ("old_claude", "claude-too-old", True),
                                                 ("no_login", "claude-not-logged-in", True)])
def test_each_verdict_is_drawn_in_the_bar_and_the_card_as_written(tmp_path, request, scene, kind, listed):
    """The bar's line and the card's words exactly; the rows under a verdict whose list reads."""
    seen = run_pair(tmp_path, request, (scene,), checks_of(kind, scene))     # the scene's checks
    _line, title, lines = LINES[kind]                                        # the words, written out
    # catches «the list could not be read (claude): …» before the verdict, or the verdict reworded by the page
    assert seen["line"] == LINES[kind][0] and seen["hover"] in (None, "")    # alone, no hover
    # catches a card that is not the verdict's, one hidden while nothing is selected, or the start card over it
    assert (seen["card"], seen["title"], seen["lines"]) == (True, title, lines)
    assert (seen["titleShown"], seen["start"], seen["label"]) == (True, False, None)
    # catches the rows hidden under a verdict whose list reads whole (old, signed out), or rows made up without one
    assert (seen["rows"] > 0) is listed
    assert {k: seen["after"][k] for k in ("line", "title", "lines")} == {k: seen[k] for k in ("line", "title", "lines")}


async def default_checks(person, app) -> dict:
    """The default scene: the bar's problem line and the card, once the start's check had time to answer."""
    page = person.page                                                       # page 1
    await unfolded(person)                                                   # the bar shown
    await until(page, "document.querySelectorAll('#sessions .row').length > 0")  # the rows drawn
    await until(page, "new Promise((done) => setTimeout(() => done(true), 1500))")  # the check answered by now
    return await page.eval(DRAWN)                                            # what the person sees


def test_nothing_of_this_in_the_default_scene(tmp_path, request):
    """A recent Claude Code, signed in: no problem line, the start card."""
    seen = run_pair(tmp_path, request, (), default_checks)                   # no scene
    # catches a verdict made up from the defaults, or the bar's line taken by the check
    assert seen["line"] is None and seen["lines"] == []
    # catches the start card replaced by a verdict's words, or its title drawn on the page
    assert (seen["label"], seen["titleShown"], seen["start"]) == ("No session selected", False, True)
