"""The notice's life and its press, in headless Chrome on the fake app with the scene `notice_stack`, the stand-in of
`test_notify_page` installed first (no desktop notification is ever made), the calm row attached in the pane.

Checked, each in a run of its own: a «needs you» of a session whose «ready» line is drawn replaces it in the same
frame; four sessions draw one line at a time, the newest taking the shown line's place; a line goes about six seconds after it is drawn, is held while the
pointer is over it, and goes about six seconds after the pointer leaves; a press opens the line's session as a press on
its row does (`select … now`), the line gone, an open panel closed; the focus in the terminal stays there while a line
is drawn and while it is pressed, and after the press the keys go to the pressed row's terminal.

Time is real: durations are the page's frame stamps (`performance.now()`), bounded with a margin.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_notice_life.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.notice_page import (FOCUS, LINES, PANEL, SCENE, frames, life, lines, lines_until, middle, moved,  # the
                                   ready, selected)                          # notice's shared parts
from tests.e2e.margin_page import list_folded                                # the list folded: lines stack there
from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome, the page
from tests.e2e.pane_page import press, release, settle                       # a press held apart; a pause
from tests.e2e.peek_page import move                                         # the pointer, by the browser
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.notice_stack import FIRST, FOURTH, SECOND, THIRD, TURN  # the moving rows

pytestmark = pytest.mark.browser                                             # collected only with --e2e
AWAY = (720, 600)                                                            # over the terminal, under no line
TERMINAL = "document.getElementById('term').contains(document.activeElement)"  # the keys go to the pane's terminal


async def replaced(person, _app) -> dict:
    """«ready» of one row, then «needs you» of the same row."""
    page, seen = person.page, {}                                             # the page; what was found
    await ready(person)                                                      # the calm row in the pane
    await list_folded(page)                                                  # folded: one line there too
    await moved(page, TURN, "finished")                                      # «your turn»: «ready»
    seen["before"] = await lines_until(page, [TURN])                         # its line
    await moved(page, TURN, "needs")                                         # the same row needs you now
    await until(page, f"{LINES}.some((l) => l.key === {json.dumps(TURN)} && l.words === 'needs you')")  # drawn
    await settle(0.5)                                                        # nothing more comes
    seen["after"] = await lines(page)                                        # the lines now
    seen["life"] = life(await frames(page), TURN)                            # each line of the row, stamped
    return seen                                                              # for the assertions


def test_a_new_event_of_the_same_session_replaces_its_line(tmp_path, request):
    """One run, every value read, then judged."""
    seen = run_pair(tmp_path, request, SCENE, replaced)                      # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    assert [(line["key"], line["words"]) for line in seen["before"]] == [(TURN, "ready")]
    # Catches: a second line for a session that already has one (the older words left standing).
    assert [(line["key"], line["words"], line["dot_cls"]) for line in seen["after"]] == [
        (TURN, "needs you", "dot orange")]
    (_drawn, swapped), (came, gone) = seen["life"]                            # the ready line, then its successor
    assert swapped == came and gone is None, seen["life"]                    # replaced in the same frame


async def four(person, _app) -> dict:
    """Four sessions turn «needs approval» one after the other."""
    page, seen = person.page, {}                                             # the page; what was found
    await ready(person)                                                      # the calm row in the pane
    await list_folded(page)                                                  # folded: one line there too
    for n, key in enumerate((FIRST, SECOND, THIRD), 1):                      # three, each drawn before the next
        await moved(page, key, "needs")                                      # «needs approval»
        seen[f"after_{n}"] = [line["key"] for line in await until(
            page, f"(l => l.some((x) => x.key === {json.dumps(key)}) && l)({LINES})")]  # its line drawn
    await moved(page, FOURTH, "needs")                                       # the fourth
    await until(page, f"{LINES}.some((l) => l.key === {json.dumps(FOURTH)})")  # drawn
    await settle(0.5)                                                        # nothing more comes
    seen["after_4"] = [line["key"] for line in await lines(page)]            # the lines now
    await person.shot("notice-02-one-line")
    seen["first"] = life(await frames(page), FIRST)                          # the oldest's stamps
    return seen                                                              # for the assertions


def test_four_sessions_draw_one_line_the_newest(tmp_path, request):
    """One run, every value read, then judged."""
    seen = run_pair(tmp_path, request, SCENE, four)                          # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: a second line stacked under the bar (over the tabs or the terminal), or an older line kept instead of
    # the newest.
    assert (seen["after_1"], seen["after_2"], seen["after_3"], seen["after_4"]) == ([FIRST], [SECOND], [THIRD], [FOURTH])
    (drawn, gone), = seen["first"]                                           # the oldest's one line
    assert gone is not None and gone - drawn < 5800, seen["first"]           # dropped by the second, not by its time


async def lived(person, _app) -> dict:
    """A line left alone; then a line with the pointer on it past nine seconds, then the pointer away."""
    page, seen = person.page, {}                                             # the page; what was found
    await ready(person)                                                      # the calm row in the pane
    await move(page, *AWAY)                                                  # the pointer under no line
    await moved(page, FIRST, "needs")                                        # a line
    await lines_until(page, [FIRST])                                         # drawn
    await lines_until(page, [], 15.0)                                        # gone on its own
    seen["alone"] = life(await frames(page), FIRST)                          # drawn and gone, stamped
    await moved(page, SECOND, "needs")                                       # another line
    drawn = await lines_until(page, [SECOND])                                # drawn
    await move(page, *middle(drawn[0]["box"]))                               # the pointer on it
    seen["over"] = await page.eval("document.querySelector('#notice .notice-line:hover') !== null")  # under it
    await person.shot("notice-03-under-the-pointer")
    since = life(await frames(page), SECOND)[0][0]                           # its first frame
    await until(page, f"performance.now() >= {since + 9000}", 15.0)          # nine seconds after, in the page
    seen["at_9s"] = [line["key"] for line in await lines(page)]              # still drawn
    if seen["at_9s"] != [SECOND]:                                            # gone under the pointer
        return seen                                                          # no leave to stamp: judged as it is
    await move(page, *AWAY)                                                  # the pointer leaves it
    seen["left"] = await until(page, "window.__left.length && window.__left")  # stamped by the page
    await lines_until(page, [], 15.0)                                        # gone after it left
    seen["held"] = life(await frames(page), SECOND)                          # drawn and gone, stamped
    return seen                                                              # for the assertions


def test_a_line_lives_six_seconds_held_under_the_pointer(tmp_path, request):
    """One run, every value read, then judged."""
    seen = run_pair(tmp_path, request, SCENE, lived)                         # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: a line that stays until pressed (the top of the window kept covered), or one gone before it is read.
    (drawn, gone), = seen["alone"]                                           # the line left alone
    assert gone is not None and 5800 <= gone - drawn <= 9000, seen["alone"]
    # Catches: a line that goes while the person is reading it with the pointer on it, or one that never goes after.
    assert seen["over"] is True and seen["at_9s"] == [SECOND]
    (_since, went), = seen["held"]                                           # the held line
    (left_at, _n), = seen["left"]                                            # the one leave
    assert went is not None and 5800 <= went - left_at <= 9000, (seen["held"], seen["left"])


async def pressed(person, _app) -> dict:
    """A line drawn, the help panel opened over the centre, then a real click on the line."""
    page, seen = person.page, {}                                             # the page; what was found
    await ready(person)                                                      # the calm row in the pane
    await moved(page, FIRST, "needs")                                        # a line
    await lines_until(page, [FIRST])                                         # drawn
    await page.eval("(document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'help'})), 1)")  # as `?`
    seen["panel_before"] = await until(page, f"(p => p === 'help' && p)({PANEL})")  # open
    box = (await lines_until(page, [FIRST]))[0]["box"]                       # still drawn, over the panel
    await page.eval("(() => { window.__note.sent.length = 0; return 1; })()")  # nothing sent yet
    await (await person.front()).mouse(*middle(box))                         # pressed and released
    seen["selected"] = await selected(page, FIRST)                           # the pane's session now
    seen["after"] = await lines_until(page, [])                              # the line gone
    seen["panel_after"] = await page.eval(PANEL)                             # no panel
    seen["sent"] = await page.eval("window.__note.sent.filter((s) => s[0] === 'select')")  # what the press sent
    return seen                                                              # for the assertions


def test_a_press_opens_the_session_as_its_row_does(tmp_path, request):
    """One run, every value read, then judged."""
    seen = run_pair(tmp_path, request, SCENE, pressed)                       # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    assert seen["panel_before"] == "help"                                    # the panel was open
    # Catches: a press that only selects (the bubble's `select`: no attach, the keys not moved), sends twice, leaves
    # its line, or opens the session under a panel that stays.
    assert seen["sent"] == [["select", {"session": FIRST, "now": True}]] and seen["selected"] == FIRST
    assert seen["after"] == "none" and seen["panel_after"] is None


async def kept_keys(person, _app) -> dict:
    """The focus in the terminal; a line drawn; a letter; the line pressed apart; a letter after."""
    page, seen = person.page, {}                                             # the page; what was found
    await ready(person)                                                      # the calm row in the pane
    await person.click_cell(2, 2)                                            # into the terminal
    await until(page, TERMINAL)                                              # its keys
    await moved(page, FIRST, "needs")                                        # a line
    box = (await lines_until(page, [FIRST]))[0]["box"]                       # drawn
    seen["focus_drawn"] = await page.eval(FOCUS)                             # still the terminal's field
    await person.type("k")                                                   # a letter for the calm row
    seen["typed"] = await person.wait_screen(lambda s: "k" in s, 5.0) is not None  # its screen shows it
    await press(page, *middle(box))                                          # down on the line
    seen["focus_press"] = await page.eval(FOCUS)                             # where the keys go then
    await release(page, *middle(box))                                        # up: a click
    seen["selected"] = await selected(page, FIRST)                           # the pressed row
    await until(page, f"window.__ade.state().terminal.session === {json.dumps(FIRST)} && {TERMINAL}")  # its keys
    await person.type("j")                                                   # a letter after the press
    seen["typed_after"] = await person.wait_screen(lambda s: "j" in s, 5.0) is not None  # on its screen
    seen["pane_after"] = await page.eval("window.__ade.state().terminal.session")  # whose screen that is
    return seen                                                              # for the assertions


def test_the_focus_stays_in_the_terminal_and_follows_the_press(tmp_path, request):
    """One run, every value read, then judged."""
    seen = run_pair(tmp_path, request, SCENE, kept_keys)                     # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: a line that takes the keys from the session being typed into, when drawn or when pressed.
    assert seen["focus_drawn"] == "xterm-helper-textarea" and seen["typed"] is True
    assert seen["focus_press"] == "xterm-helper-textarea"
    # Catches: a press after which the keys stay in the list instead of the opened session's terminal.
    assert seen["selected"] == FIRST and seen["typed_after"] is True and seen["pane_after"] == FIRST
