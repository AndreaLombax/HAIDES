"""A double press on a session's name renames it with the list's edit mode OFF too (the person double-pressed a name
and could not rename it, on any row; his request was «double click to rename a session», with no mode in it), in
headless Chrome on the fake app. Every double press is a real one
(`tests/e2e/double_press.py`: `clickCount` 1, then 2, through the browser's protocol); every command the page sends is
recorded with its arguments; no session is started.

1. With the scene `waits`, the mode off, NEW selected: a double press on DONE's name (a row that is NOT the selected
   one, so its two presses open it and the pane attaches its terminal) opens the field holding the name, with the
   focus; the attach and its request for the focus come, and so does a push of the list (BUSY stopped meanwhile): the
   field stays open, focused, with the letters typed; ↵ sends `rename` and the row is drawn with the new name.
2. Outside the mode a double press on a row's second line, or on a word of an open field, opens nothing.
3. With the scene `hidden`, the filter's line open: a double press on a hidden entry opens no field.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_rename_outside.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.double_press import double_press_on                           # a real double press
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.test_edit_mode import SENT, TAKE                              # every command and its arguments
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.waits import BUSY, DONE, NEW                         # three rows of the scene

pytestmark = pytest.mark.browser                                             # collected only with --e2e
NAME = '#sessions .row[data-key="%s"] .name'                                 # a row's name
SECOND = '#sessions .row[data-key="%s"] .line + .line'                       # a row's second line: not its name
FIELD = "(f => f ? f.value : null)(document.querySelector('#sessions .rename-field'))"  # the field's text, or null
FIELD_OPEN = "!!document.querySelector('#sessions .rename-field')"            # the field is open
IN_FIELD = "!!(document.activeElement && document.activeElement.classList.contains('rename-field'))"  # typing goes there
SELECTED = "window.__ade.state().view.selected"                              # the selection, as pushed
ATTACHED = ("(t => t.kind === 'attach' && t.session === %s && t.alive && !t.card)"
            "(window.__ade.state().terminal)")                               # the pane holds that row's live pty
WORDS = "document.querySelector('#sessions .row[data-key=\"%s\"] .words').textContent"  # a row's words, as drawn
ROW_NAME = "window.__ade.state().rows.find((r) => r.key === %s).name"        # a row's name, as pushed
MODE_ON = "!!document.querySelector('#sessions .section-head .pencil.on')"   # the edit mode is on


async def opened_outside(person) -> dict:
    """The mode off, NEW selected: a double press on DONE's name, the attach and a push of the list, letters, ↵."""
    page, seen = person.page, {}                                             # the page; per step
    seen["mode"] = await page.eval(MODE_ON)                                  # off
    await page.eval(TAKE)                                                    # nothing recorded before
    busy_words = await page.eval(WORDS % BUSY)                               # BUSY works
    await double_press_on(person, NAME % DONE)                               # pressed twice, on its name
    await until(page, FIELD_OPEN, 5.0)                                       # the field, in place of the name
    seen["opened"] = [await page.eval(FIELD), await page.eval(IN_FIELD)]     # its text, its focus
    await until(page, ATTACHED % json.dumps(DONE), 8.0)                      # the pane attached DONE's terminal
    await settle(1.0)                                                        # the request for the focus has come
    seen["attached"] = [await page.eval(FIELD), await page.eval(IN_FIELD), await page.eval(SELECTED)]
    await person.type("renamed")                                             # over the selected name
    await command(page, "stop", {"session": BUSY})                           # a change of the list, the field open
    await until(page, f"{WORDS % BUSY} !== {json.dumps(busy_words)}", 8.0)   # its push drawn
    seen["pushed"] = [await page.eval(FIELD), await page.eval(IN_FIELD)]     # the field as it was
    await person.shot("rename-outside-01-field")
    await person.key("Enter"); await settle(1.5)                             # saved, its push drawn
    seen["sent"] = await page.eval(TAKE)                                     # every command, in order
    seen["after"] = [await page.eval(FIELD), await page.eval(ROW_NAME % json.dumps(DONE))]  # closed; the name
    return seen


async def nothing_opened(person) -> dict:
    """The mode off: a double press on a second line; a field opened on NEW, letters, a double press on its word."""
    page, seen = person.page, {}                                             # the page; per step
    await page.eval(TAKE)                                                    # nothing recorded before
    await double_press_on(person, SECOND % NEW); await settle(1.0)           # NEW's second line, twice
    seen["second"] = [await page.eval(FIELD), await page.eval(TAKE)]
    await double_press_on(person, NAME % NEW); await until(page, FIELD_OPEN, 5.0)  # a field on NEW
    await settle(1.0); await person.type("word"); await settle(0.3)          # letters over the name
    await page.eval(TAKE)                                                    # the two presses' opens
    await double_press_on(person, "#sessions .rename-field"); await settle(0.8)  # on the typed word
    seen["inside"] = [await page.eval(FIELD), await page.eval(IN_FIELD), await page.eval(TAKE)]
    await person.key("Escape"); await settle(0.5)                            # cancelled: nothing sent
    seen["esc"] = [await page.eval(FIELD), await page.eval(TAKE)]
    return seen


async def waits_checks(person, _app) -> dict:
    """From the list, NEW selected, the mode off."""
    page = person.page                                                       # the page
    await unfolded(person)                                                   # the manager, the focus in the list
    await page.eval(SENT)                                                    # every command and its arguments
    await person.key("ArrowDown")                                            # NEW selected (an arrow: no attach)
    await until(page, f"{SELECTED} === {json.dumps(NEW)}", 5.0)
    await settle(0.5)
    return {"renamed": await opened_outside(person), "nothing": await nothing_opened(person)}


async def hidden_checks(person, _app) -> dict:
    """The filter's line open on the scene's hidden entries; a double press on the first."""
    page = person.page                                                       # the page
    await unfolded(person)                                                   # the manager, the focus in the list
    await person.key("/"); await settle(0.6)                                 # the line
    await person.type("hidden"); await settle(1.0)                           # only hidden entries hold it
    await until(page, "!!document.querySelector('#sessions .filter-hidden .name')", 5.0)
    await double_press_on(person, "#sessions .filter-hidden .name"); await settle(1.0)  # on an entry's name
    return {"field": await page.eval(FIELD)}


def test_a_double_press_on_a_name_renames_with_the_mode_off(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("waits",), waits_checks)             # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    r, n = seen["renamed"], seen["nothing"]                                  # the two parts
    # Catches the defect he met: a double press outside the mode that opens no field.
    assert r["mode"] is False and r["opened"] == ["made-up finished", True]
    # Catches: the pane's attach, or its request for the focus, that closes the field or takes its keys.
    assert r["attached"] == ["made-up finished", True, DONE]
    # Catches: a push of the list that redraws the name over the field, or takes its focus or its letters.
    assert r["pushed"] == ["renamed", True]
    # Catches: presses outside the mode that no longer open the row as a press does; ↵ that sends nothing or twice.
    assert r["sent"] == [["select", {"session": DONE, "now": True}], ["select", {"session": DONE, "now": True}],
                         ["stop", {"session": BUSY}], ["rename", {"session": DONE, "label": "renamed"}]]
    # Catches: a rename sent but not drawn, or a field left open after ↵.
    assert r["after"] == [None, "renamed"]
    # Catches: a double press on a row's second line taken as one on its name.
    assert n["second"] == [None, [["select", {"session": NEW, "now": True}], ["select", {"session": NEW, "now": True}]]]
    # Catches: a double press on a word of the open field that reopens it (the letters lost) or sends anything.
    assert n["inside"] == ["word", True, []] and n["esc"] == [None, []]


def test_a_double_press_on_a_hidden_entry_opens_no_field(tmp_path, request):
    """The filter's hidden entry is no row: its double press opens no rename field."""
    seen = run_pair(tmp_path, request, ("hidden",), hidden_checks)           # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: a double press on a hidden entry's name taken as one on a row's name (a field opened there).
    assert seen["field"] is None
