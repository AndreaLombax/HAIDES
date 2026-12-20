"""A highlight of the filter's line ends when the person acts elsewhere, in headless Chrome at 1440×900 on the fake
app. No session is started (a press on a row attaches the fake app's stand-in).

1. Scene `hidden`: a text whose hidden entries match, ↓ onto an entry; a character typed → no entry highlighted, at
   once and after the push. ↓ onto an entry again; a press on a row → none highlighted; then with the keys in the
   list ↵ sends no `restore` and opens the selected row (the keys go to its terminal).
2. Scene `folders_offer`: ↓ onto the first folder line; a character typed → no line highlighted at once (before the
   push removes the offer). The text taken back, ↓ onto it again; a press on a row → none highlighted; then with the
   keys in the list ↵ sends no `filter-folder` and opens the selected row.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_filter_highlight_ends.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command                                      # a command from the page
from tests.e2e.shell_page import IN_TERM                                     # the keys in the session's terminal
from tests.e2e.test_edit_mode import SENT, TAKE, to_list                     # every command sent; the list's keys
from tests.e2e.test_window import click_row, frames, until                   # a row pressed; two frames; a condition
from tests.fakes.scenes.folders_offer import PINNED                          # the offer scene's first row
from tests.fakes.scenes.hidden import LISTED, OTHER                          # the hidden scene's two rows

pytestmark = pytest.mark.browser                                             # collected only with --e2e
LIT = ("document.querySelectorAll('#sessions :is(.filter-hidden, .filter-folder, .filter-folders-more).chosen')"
       ".length")                                                            # how many lines are highlighted
FIELD = "document.activeElement.className === 'filter-field'"               # the field has the keys
TEXT = "window.__ade.state().view.filter === %r"                             # the text, as pushed
SELECTED = "window.__ade.state().view.selected === %r"                       # a row selected, as pushed
HIDDEN_DRAWN = "!!document.querySelector('#sessions .filter-hidden')"        # hidden entries drawn
OPEN = "!!document.querySelector('#sessions .filter-folder')"                # the offer drawn
LIVE = "(t => t.kind === 'attach' && t.alive && t.session === %r && !t.card)(window.__ade.state().terminal)"  # live


async def pressed_then_enter(person, row: str) -> dict:
    """A real press on `row`: the highlights read at once; its terminal live; then ↵ with the keys in the list."""
    page, seen = person.page, {}                                             # the page; per step
    await click_row(person, row); seen["pressed"] = await page.eval(LIT)     # read at once, no push awaited
    await until(page, LIVE % row, 20.0); await until(page, IN_TERM, 5.0)     # opened: the keys in its terminal
    await to_list(page); await page.eval(TAKE)                               # the keys in the list; nothing sent yet
    await person.key("Enter"); await frames(page)                            # ↵ from the list
    seen["enter"] = [[c[0] for c in await page.eval(TAKE)], await page.eval(IN_TERM)]  # what it sent; where it went
    return seen


async def entries(person, _app) -> dict:
    """A hidden entry highlighted: a character typed; then a row pressed and ↵ from the list."""
    page, seen = person.page, {}                                             # the page; per step
    await unfolded(person); await page.eval(SENT)                            # the manager; every command recorded
    await person.key("/"); await until(page, FIELD, 5.0)                     # the line, its field
    await person.type("garde"); await until(page, TEXT % "garde", 5.0); await until(page, HIDDEN_DRAWN, 5.0)
    assert (await command(page, "select", {"session": LISTED}))["ok"]         # the first row, by the command
    await until(page, SELECTED % LISTED, 5.0)                                # pushed
    await person.key("ArrowDown"); await until(page, SELECTED % OTHER, 5.0)  # the last row
    await person.key("ArrowDown"); seen["typed_before"] = await page.eval(LIT)  # past it: the first hidden entry
    await person.type("n"); seen["typed_now"] = await page.eval(LIT)         # read at once, before the push
    await until(page, TEXT % "garden", 5.0); await frames(page); seen["typed_pushed"] = await page.eval(LIT)
    await person.key("ArrowDown"); seen["press_before"] = await page.eval(LIT)  # an entry highlighted again
    return {**seen, **await pressed_then_enter(person, LISTED)}              # a row pressed, then ↵


async def offer(person, _app) -> dict:
    """A folder line highlighted: a character typed; then a row pressed and ↵ from the list."""
    page, seen = person.page, {}                                             # the page; per step
    await unfolded(person); await page.eval(SENT)                            # the manager; every command recorded
    await person.key("/"); await until(page, OPEN, 5.0)                      # the line, the offer
    await person.key("ArrowDown"); seen["typed_before"] = await page.eval(LIT)  # the first folder line
    await person.type("m"); seen["typed_now"] = await page.eval(LIT)         # read at once, before the push
    await person.key("Backspace"); await until(page, TEXT % "", 5.0); await until(page, OPEN, 5.0)  # the offer back
    await person.key("ArrowDown"); seen["press_before"] = await page.eval(LIT)  # the first folder line again
    return {**seen, **await pressed_then_enter(person, PINNED)}              # a row pressed, then ↵


def test_a_hidden_entry_highlighted_ends_at_a_typed_character_and_at_a_row_pressed(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("hidden",), entries)                 # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: an entry left inverse after the person typed or pressed a row, then restored by ↵ from the list
    # instead of the selected row opened.
    assert [seen[k] for k in ("typed_before", "typed_now", "typed_pushed", "press_before", "pressed")] == [1, 0, 0, 1, 0]
    assert "restore" not in seen["enter"][0] and seen["enter"][1] is True


def test_a_folder_line_highlighted_ends_at_a_typed_character_and_at_a_row_pressed(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("folders_offer",), offer)            # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: a folder line left highlighted after the person typed or pressed a row, then chosen by ↵ from the list
    # instead of the selected row opened.
    assert [seen[k] for k in ("typed_before", "typed_now", "press_before", "pressed")] == [1, 0, 1, 0]
    assert "filter-folder" not in seen["enter"][0] and seen["enter"][1] is True
