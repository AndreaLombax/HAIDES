"""A list in the new-session panel moves nothing under it (measured on 2026-11-20: at the folder table's last notch
`… n more` went and took 22 px with it, and the blocks under
it jumped, 425 → 403, 522 → 500, 593 → 571 at 1440×900). Its height follows the number of its rows and never its
position: all the rows when they fit its bound, else its bound of rows and the hint's line (six for the folder table).
In headless Chrome on the fake app: real wheel notches over the fifteen-folder table of the scene `folders`, from the
first notch to the end and back, at 1440×900 and at 1280×800; the table's height on the scenes `field` (four used
folders), `table6` (six) and `table7` (seven). No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_panel_lists_still.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker, the scenes

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
FRAMES = "new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(() => r(1))))"  # laid out, drawn
TOPS = """(() => { const q = (s) => document.querySelector(s), heads = document.querySelectorAll('.panel-new > .field-head');
  const top = (e) => Math.round(e.getBoundingClientRect().top * 10) / 10, t = q('.panel-new .folders');
  const body = t.querySelector(':scope > .list-body'), more = t.querySelector(':scope > .list-more');
  const b = body.getBoundingClientRect(), whole = [...body.children].filter((r) => { const k = r.getBoundingClientRect();
    return !r.hidden && k.top >= b.top - 0.5 && k.bottom <= b.bottom + 0.5; }).length;
  return { other: top(heads[1]), prompt: top(heads[2]), start: top(q('.panel-new .act.start')),
    table: Math.round(t.getBoundingClientRect().height * 10) / 10, whole, hint: more.hidden ? null : more.textContent }; })()"""
CENTRE = ("(r => [r.left + r.width / 2, r.top + r.height / 2])"
          "(document.querySelector('.panel-new .folders > .list-body').getBoundingClientRect())")  # the wheel's place
NOTCHES = 12                                                                 # past the fifteen rows' end (nine more)


async def open_panel(person, width: int, height: int, first: bool = True) -> None:
    """The window at a size (the manager unfolded the first time), the new-session panel as `+` opens it."""
    if first:                                                                # once a run: Ctrl+Q again would fold
        await unfolded(person)                                               # 1440×900, the list's keys
    await person.page.viewport(width, height)                                # the size asked
    await person.page.eval("(document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'new'})), 1)")  # `+`
    await until(person.page, "!!document.querySelector('.panel-new .other-box')")  # open


async def walk(person, width: int, height: int, first: bool) -> list:
    """The panel at one size: the measures as opened, after each notch down to the end and past it, then up."""
    page = person.page                                                       # the page
    await until(page, "window.__ade.state().panels.folders.length === 15")   # the scene's rows listed
    await open_panel(person, width, height, first)                           # open at that size
    await page.eval(FRAMES)                                                  # laid out
    seen = [await page.eval(TOPS)]                                           # as opened
    x, y = await page.eval(CENTRE)                                           # over the rows
    for delta in [100] * NOTCHES + [-100] * NOTCHES:                         # down past the end, then back up
        await page.wheel(x, y, delta)                                        # one notch
        await page.eval(FRAMES)                                              # laid out
        seen.append(await page.eval(TOPS))                                   # as drawn
    await person.shot(f"panel-lists-still-{width}")                          # back at the top
    await person.key("Escape")                                               # the panel closed (the prompt's Esc)
    await until(page, "document.getElementById('panel').hidden")             # closed
    return seen                                                              # one entry per notch


async def fifteen(person, _app) -> dict:
    """The fifteen-folder table walked at the two sizes."""
    return {"1440": await walk(person, 1440, 900, True), "1280": await walk(person, 1280, 800, False)}


def test_the_blocks_under_the_folder_table_stay_at_every_notch(tmp_path, request):
    """The table's height constant, so «Another folder», «First prompt» and the buttons stay."""
    seen = run_pair(tmp_path, request, ("folders",), fifteen)                # one run, both sizes
    print(f"seen: {json.dumps(seen)}")                                       # every value, before any is judged
    for size, notches in seen.items():                                       # each size
        first = notches[0]                                                   # as opened
        # Catches: the hint's line given back at the end (the blocks under the table 22 px higher at the last notch).
        assert [(n["other"], n["prompt"], n["start"], n["table"]) for n in notches] == \
               [(first["other"], first["prompt"], first["start"], first["table"])] * len(notches), size
        # Catches: a table whose bound moved (six 32 px rows and the hint's 22 px line: 214 px with fifteen folders).
        assert (first["table"], first["whole"], first["hint"]) == (214, 6, "… 9 more"), size
        assert notches[NOTCHES]["hint"] is None and notches[NOTCHES]["whole"] >= 6, size  # the end: no hint


async def heights(person, _app) -> dict:
    """The table as opened at 1440×900."""
    await open_panel(person, 1440, 900)                                      # open
    await person.page.eval(FRAMES)                                           # laid out
    return await person.page.eval(TOPS)                                      # its measures


@pytest.mark.parametrize("scene, table, whole, hint", [
    ("field", 128, 4, None),                                                 # four folders: four rows, no hint
    ("table6", 192, 6, None),                                                # six: the bound, no hint
    ("table7", 214, 6, "… 1 more"),                                          # seven: the bound and the hint's line
])
def test_the_folder_table_is_as_high_as_its_rows_up_to_its_bound(tmp_path, request, scene, table, whole, hint):
    """All the rows when they fit, else six and the hint's line."""
    seen = run_pair(tmp_path, request, (scene,), heights)                    # one run
    print(f"seen: {json.dumps(seen)}")                                       # every value, before any is judged
    # Catches: a table that keeps the bound's height with fewer rows, cuts the sixth row, or hides the seventh silently.
    assert (seen["table"], seen["whole"], seen["hint"]) == (table, whole, hint)
