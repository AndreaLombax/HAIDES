"""↵ in the edit mode acts on the filter's highlight, in headless Chrome at 1440×900 on the fake app with the scene
`folders_offer`. No session is started. The edit mode on and the filter's line open with the offer drawn: nothing
highlighted, a row selected, ↵ from the list renames it, as it does today (Esc cancels); then ↓ onto the first folder
line and, with the keys in the list, ↵ chooses that folder and opens no rename field.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_filter_edit_enter.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command                                      # a command from the page
from tests.e2e.test_edit_mode import FIELD_OPEN, PENCIL, SENT, TAKE, to_list  # the mode; the commands; the list
from tests.e2e.test_window import frames, until                              # two frames; a page condition
from tests.fakes.scenes.folders_offer import PINNED, WORK_API                # the first row; the first folder

pytestmark = pytest.mark.browser                                             # collected only with --e2e
MODE_ON = "!!document.querySelector('#sessions .section-head .pencil.on')"   # the edit mode on
OPEN = "!!document.querySelector('#sessions .filter-folder')"                # the offer drawn
LIT = "document.querySelectorAll('#sessions .filter-folder.chosen').length"  # folder lines highlighted
FIELD = "document.activeElement.className === 'filter-field'"               # the filter's field has the keys
SELECTED = "window.__ade.state().view.selected === %r"                       # a row selected, as pushed


async def enter(person) -> list:
    """↵ from the list: the commands it sent and whether a rename field is open after it."""
    page = person.page                                                       # the page
    await to_list(page); await page.eval(TAKE)                               # the keys in the list; nothing sent yet
    await person.key("Enter"); await frames(page)                            # ↵, drawn
    return [await page.eval(TAKE), await page.eval(FIELD_OPEN)]              # sent; renamed


async def checks(person, _app) -> dict:
    """The mode on, the line open: ↵ with nothing highlighted; Esc; ↓ onto a folder line, ↵."""
    page, seen = person.page, {}                                             # the page; per step
    await unfolded(person); await page.eval(SENT)                            # the manager; every command recorded
    await page.eval(PENCIL); await until(page, MODE_ON, 5.0)                 # the edit mode
    await person.key("/"); await until(page, OPEN, 5.0)                      # the line, the offer, none highlighted
    assert (await command(page, "select", {"session": PINNED}))["ok"]         # a row selected, by the command
    await until(page, SELECTED % PINNED, 5.0)                                # pushed
    seen["nothing"] = await enter(person)                                    # the rename, as today
    await person.key("Escape"); await until(page, f"!{FIELD_OPEN}", 5.0)     # the rename cancelled
    await person.key("/"); await until(page, FIELD, 5.0)                     # the line's field again
    await person.key("ArrowDown"); seen["lit"] = await page.eval(LIT)        # the first folder line highlighted
    seen["highlighted"] = await enter(person)                                # ↵ from the list on it
    return seen


def test_enter_in_the_edit_mode_chooses_the_highlighted_folder_and_else_renames(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("folders_offer",), checks)           # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: ↵ that no longer renames the selected row when nothing of the filter's line is highlighted.
    assert ["filter-folder" in [c[0] for c in seen["nothing"][0]], seen["nothing"][1]] == [False, True]
    # Catches: the selected row renamed while a folder line is highlighted (the edit mode asked before the filter).
    assert seen["lit"] == 1 and seen["highlighted"] == [[["filter-folder", {"folder": WORK_API}]], False]
