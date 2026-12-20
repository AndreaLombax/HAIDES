"""A double press on a name renames it, in the list's edit mode and outside it; one press selects in the mode
(«double click to rename a session because it's annoying clicking on it and rename automatically»), in headless
Chrome on the fake app with the scene `waits`, the focus in the list. Every double press is a real one (`tests/e2e/double_press.py`: `clickCount` 1,
then 2, through the browser's protocol), every command the page sends is recorded with its arguments.

In the mode: a press on a row's name selects that row and opens no field; a double press on a name sends two plain
`select`s of that row (its two presses), then opens the field holding the name; letters typed in the field, then a
double press on a word of it: the field stays open with the typed text, nothing is said and nothing is sent; ↵ sends
`rename`; a double press on a row's second line opens no field. Outside the mode a double press on a name opens the row
as a press does (`select … now`, twice), then the field holding the name (changed at the person's request: «no
field» became «the field»; `tests/e2e/test_rename_outside.py` checks the rest outside the mode); Esc closes it. No
press in the mode wakes or restarts anything: nothing but plain `select`s and the one `rename` is sent. No session is
started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_rename_twice.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.double_press import double_press_on                           # a real double press
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import settle                                       # a pause for a push
from tests.e2e.test_edit_mode import SENT, TAKE, press_on, to_list           # the record; one real click; the list
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.waits import DONE, FLIP, NEW                         # three calm rows of the scene

pytestmark = pytest.mark.browser                                             # collected only with --e2e
NAME = '#sessions .row[data-key="%s"] .name'                                 # a row's name
SECOND = '#sessions .row[data-key="%s"] .line + .line'                       # a row's second line: not its name
FIELD = "(f => f ? f.value : null)(document.querySelector('#sessions .rename-field'))"  # the field's text, or null
FIELD_OPEN = "!!document.querySelector('#sessions .rename-field')"            # the field is open
IN_FIELD = "!!(document.activeElement && document.activeElement.classList.contains('rename-field'))"  # typing goes there
SAID = "document.querySelector('#keymenu .said').textContent"               # the page's message line
SELECTED = "window.__ade.state().view.selected"                              # the selection, as pushed


async def outside_the_mode(person) -> dict:
    """A double press on DONE's name with the mode off: the row opened as a press opens it, twice, then the field;
    Esc closes it."""
    page = person.page                                                       # page 1
    await page.eval(TAKE)                                                    # nothing recorded before
    await double_press_on(person, NAME % DONE); await settle(1.0)            # pressed twice
    seen = {"field": await page.eval(FIELD), "sent": await page.eval(TAKE), "selected": await page.eval(SELECTED)}
    await person.key("Escape"); await settle(0.4)                            # the field closed, nothing sent
    return seen


async def in_the_mode(person) -> dict:
    """The mode on: a press on a name, a double press on a name, letters and a double press inside the field, ↵, then
    a double press on a second line."""
    page, seen = person.page, {}                                             # the page; per case
    await to_list(page); await person.key("m"); await settle(0.4)            # the mode, from the list
    await page.eval(TAKE)                                                    # nothing recorded before
    await press_on(person, NAME % FLIP); await settle(0.8)                   # one press on a name
    seen["press"] = [await page.eval(FIELD), await page.eval(TAKE), await page.eval(SELECTED)]
    await double_press_on(person, NAME % DONE); await until(page, FIELD_OPEN, 5.0)  # a double press on a name
    await settle(0.8)                                                        # the two selects' pushes drawn
    seen["double"] = [await page.eval(FIELD), await page.eval(TAKE), await page.eval(SELECTED),
                      await page.eval(IN_FIELD)]
    await person.shot("rename-twice-01-field")
    said = await page.eval(SAID)                                             # the line before the field's own press
    await person.type("twice"); await settle(0.3)                            # letters, over the selected name
    await double_press_on(person, "#sessions .rename-field"); await settle(0.6)  # on the typed word
    seen["inside"] = [await page.eval(FIELD), await page.eval(TAKE), said, await page.eval(SAID),
                      await page.eval(IN_FIELD)]
    await person.key("Enter"); await settle(0.8)                             # saved
    seen["enter"] = [await page.eval(TAKE), await page.eval(FIELD)]
    await double_press_on(person, SECOND % NEW); await settle(0.8)           # a row's second line, twice
    seen["second"] = [await page.eval(FIELD), await page.eval(TAKE), await page.eval(SELECTED)]
    await person.shot("rename-twice-02-second-line")
    return seen


async def checks(person, _app) -> dict:
    """Outside the mode first, then in it, from the list, NEW selected."""
    page = person.page                                                       # the page
    await unfolded(person)                                                   # the manager, the focus in the list
    await page.eval(SENT)                                                    # every command and its arguments
    await person.key("ArrowDown")                                            # NEW selected
    await until(page, f"{SELECTED} === {json.dumps(NEW)}", 5.0)
    await settle(0.5); await page.eval(TAKE)
    return {"outside": await outside_the_mode(person), "mode": await in_the_mode(person)}


def test_a_double_press_on_a_name_renames_in_the_mode_and_one_press_selects(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("waits",), checks)                   # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    o, m = seen["outside"], seen["mode"]                                     # the two parts
    # Catches: a double press outside the mode that opens no field (the defect the person met), or one that no longer
    # opens the row as a press does.
    assert o == {"field": "made-up finished", "selected": DONE, "sent": [["select", {"session": DONE, "now": True}],
                                                                         ["select", {"session": DONE, "now": True}]]}
    # Catches: one press on a name that still opens the field (the remark), or one that opens or wakes the row.
    assert m["press"] == [None, [["select", {"session": FLIP}]], FLIP]
    # Catches: a double press that opens no field, opens it on another row, or sends `now`/`open` (a wake).
    assert m["double"] == ["made-up finished", [["select", {"session": DONE}], ["select", {"session": DONE}]], DONE,
                           True]
    # Catches: a double press inside the open field that reopens it (the typed text lost) or says
    # «rename: no session is selected».
    assert m["inside"][0:2] == ["twice", []] and m["inside"][3] == m["inside"][2] and m["inside"][4] is True
    # Catches: ↵ in a field opened by a double press that sends nothing, or sends twice.
    assert m["enter"] == [[["rename", {"session": DONE, "label": "twice"}]], None]
    # Catches: a double press on the row's second line taken as one on its name (a field opened there).
    assert m["second"] == [None, [["select", {"session": NEW}], ["select", {"session": NEW}]], NEW]
