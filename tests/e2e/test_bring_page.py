"""A session of another terminal brought here, seen on the page: headless Chrome on the fake app with
the scene `bring`, whose hang-up and resume each wait until the check lets them go (a `restart` of `GO`). Two presses
on `HERE`'s control send `bring` once; `Bringing it here…` shows with its spinner while the steps are held; then the
background row of the conversation is selected at the place `HERE` had, its terminal shown. Each failure's card, in
the app's words with what still works: `STAYS` (the control again), `REFUSES` (the system's words), `NO_RESUME` (a
click on the card tries again, and then it is brought), `COPIES` (the copy left listed). A refused answer is said on
the key menu's message line. No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_bring_page.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import SENT, command, press, release, settle       # commands; a press held apart
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.bring import (COPIES, COPY, GO, HERE, HERE_BG, NO_RESUME, NO_RESUME_BG, NOT_CONTINUED,  # rows
                                      REFUSES, STAYS)

pytestmark = pytest.mark.browser                                             # collected only with --e2e
CARD = """(() => { const s = window.__ade.state(), c = s.terminal.card, el = document.querySelector('.pane-card');
  const title = document.querySelector('.pane-card-title');
  return {selected: s.view.selected, kind: c && c.kind, title: c && c.title, lines: c && c.lines,
          control: c && c.control && c.control.words, opens: c && c.opens, drawn: !el.hidden,
          spinner: getComputedStyle(title, '::before').content, pty: s.terminal.kind,
          said: (document.querySelector('#keymenu .said') || {}).textContent || ''}; })()"""  # the pane as drawn
CENTRE = """(sel => { const e = document.querySelector(sel); const r = e.getBoundingClientRect();
  return [r.left + r.width / 2, r.top + r.height / 2]; })"""                # the middle of an element
TO_LIST = "(document.dispatchEvent(new CustomEvent('ade:focus', {detail: 'list'})), 1)"  # the list takes the keys
PLACE = "(k => window.__ade.state().rows.findIndex((r) => r.key === k))"     # a row's place in the list
GLYPHS = {'"◐"', '"◓"', '"◑"', '"◒"'}                                        # the spinner's glyphs, as CSS writes them


async def click(page, selector: str) -> None:
    """A real press and release of the main button in the middle of `selector`."""
    xy = await page.eval(f"{CENTRE}({json.dumps(selector)})")                # its middle
    await press(page, *xy)                                                   # down
    await release(page, *xy)                                                 # up


async def pressed_twice(person, key: str) -> None:
    """`key` selected as an arrow selects it, the focus in the list, its card's control clicked twice."""
    page = person.page                                                       # page 1
    await command(page, "select", {"session": key})                          # selected
    await until(page, f"(c => c && c.control)(window.__ade.state().terminal.card) && "
                      f"window.__ade.state().view.selected === {json.dumps(key)}", 5.0)
    await page.eval(TO_LIST)                                                 # the keys in the list
    await settle(0.3)
    await click(page, ".pane-card-control")                                  # the first press
    await settle(0.3)
    await click(page, ".pane-card-control")                                  # the second


async def go(page) -> None:
    """Let one held step go (a hang-up, or a resume)."""
    await command(page, "restart", {"session": GO})                          # the scene's trigger


async def brought(person, seen) -> None:
    """`HERE`: two presses, `Bringing it here…` while held, then its background row selected and attached."""
    page = person.page                                                       # page 1
    seen["place_before"] = await page.eval(f"{PLACE}({json.dumps(HERE)})")   # where it is listed
    await page.eval(SENT)                                                    # every command from now on
    await pressed_twice(person, HERE)                                        # two presses
    seen["bringing"] = await until(page, f"(c => c.kind === 'bringing' && c)({CARD})", 5.0)
    seen["sent"] = await page.eval("window.__sent.filter((n) => n === 'bring')")  # once
    await person.shot("bring-page-01-bringing")
    await go(page)                                                           # the hang-up goes
    await settle(1.5)                                                        # it ended; the resume is held
    seen["held"] = await page.eval(CARD)                                     # still bringing
    await go(page)                                                           # the resume goes
    await until(page, f"window.__ade.state().view.selected === {json.dumps(HERE_BG)}", 10.0)
    seen["attached"] = await until(page, f"(c => c.pty === 'attach' && !c.kind && c)({CARD})", 10.0)
    seen["place_after"] = await page.eval(f"{PLACE}({json.dumps(HERE_BG)})")  # its place
    await person.shot("bring-page-02-brought")


async def failure(person, seen, key: str, steps: int, name: str) -> None:
    """`key`: two presses, `steps` held steps let go, then its card `not_brought` as drawn."""
    page = person.page                                                       # page 1
    await pressed_twice(person, key)                                         # two presses
    await until(page, f"(c => c.kind === 'bringing')({CARD})", 5.0)          # under way
    for _ in range(steps):                                                   # the held steps
        await go(page)                                                       # let go
    seen[name] = await until(page, f"(c => c.kind === 'not_brought' && c.said && c)({CARD})", 15.0)
    await person.shot(f"bring-page-{name}")


async def tried_again(person, seen) -> None:
    """`NO_RESUME`'s card that opens, clicked: a retry, let go, brings it here."""
    page = person.page                                                       # page 1
    await click(page, ".pane-card-title")                                    # a click on the card that opens
    seen["retry"] = await until(page, f"(c => c.kind === 'bringing' && c)({CARD})", 5.0)
    await go(page)                                                           # the resume goes
    await until(page, f"window.__ade.state().view.selected === {json.dumps(NO_RESUME_BG)}", 10.0)
    seen["retried"] = await page.eval(CARD)                                  # brought


async def checks(person, _app) -> dict:
    """The happy path, then each failure, then the retry."""
    seen = {}                                                                # what was found
    await unfolded(person)                                                   # the manager, the focus in the list
    await brought(person, seen)                                              # `HERE`
    await failure(person, seen, STAYS, 1, "stays")                           # the hang-up, then the bound
    await failure(person, seen, REFUSES, 1, "refuses")                       # the hang-up, refused
    await failure(person, seen, COPIES, 2, "copies")                         # the hang-up and the resume
    seen["copy_listed"] = await page_has(person.page, COPY)                  # left listed
    await failure(person, seen, NO_RESUME, 2, "no_resume")                   # the hang-up and the failed resume
    await tried_again(person, seen)                                          # a click tries again
    return seen                                                              # for the assertions


async def page_has(page, key: str) -> bool:
    """True when the list draws the row `key`."""
    return await page.eval(f"!!document.querySelector('#sessions .row[data-key={json.dumps(key)}]')")


def test_a_session_of_another_terminal_is_brought_here_by_two_presses(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("bring",), checks)                   # the scene
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    bringing = seen["bringing"]                                              # the pane while held
    # Catches: a bring sent at one press or twice, no card while the steps run, or a loader with no spinner.
    assert seen["sent"] == ["bring"] and (bringing["title"], bringing["lines"], bringing["control"]) == (
        "Bringing it here…", [], None) and bringing["spinner"] in GLYPHS
    assert seen["held"]["kind"] == "bringing" and seen["held"]["selected"] == HERE  # held across the polls
    # Catches: the brought row selected elsewhere than at the place the interactive row had, or not attached.
    assert seen["attached"]["selected"] == HERE_BG and seen["place_after"] == seen["place_before"]
    title = "Not brought here"                                               # every failure's
    # Catches: a failure that says what is not so, or hides what still works; a refusal not said on the message line.
    assert (seen["stays"]["title"], seen["stays"]["lines"], seen["stays"]["control"]) == (
        title, ["It did not end there."], "bring it here")
    assert seen["stays"]["said"] == "bring: It did not end there."           # the refused answer, said
    assert seen["refuses"]["lines"] == ["It did not end there.", "Operation not permitted", "Nothing was changed."]
    assert seen["refuses"]["control"] == "bring it here"                     # the control again
    assert seen["copies"]["lines"] == ["Claude Code started a copy: the session is still open in the other terminal."]
    assert seen["copies"]["control"] is None and seen["copy_listed"] is True  # the copy left listed
    assert seen["no_resume"]["lines"] == ["It ended there and could not be continued here.", NOT_CONTINUED.strip(),
                                          "↵ or a click tries again."] and seen["no_resume"]["opens"] is True
    # Catches: a click on the card that does not try again, or a retry that does not bring it here.
    assert seen["retry"]["kind"] == "bringing" and seen["retried"]["selected"] == NO_RESUME_BG
