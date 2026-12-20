"""The new-session panel's folder table and «Another folder» (in the
person's words: «Folders need to be scrollable after a while, like files/session/artifact … The folder box should be
separated like the prompt box»). On the fake app with the scene `folders` (fifteen folders that sessions run in) in
headless Chrome at 1440×900: six rows shown and `… 9 more`; a wheel notch moves one row; ↓ keeps the chosen row in
view; ↓ from the table's last row goes to the field and ↑ comes back; a row chosen unlights the field's box and the
field focused unlights the row; the block's rule, head and box at the measures of «First prompt». No session is
started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_panel_table.py [--shots DIR]
"""
import asyncio                                                               # pauses

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome
from tests.e2e.test_settings import click                                    # a real click
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.folders import LONG                                  # the scene's long folder (made up)

pytestmark = pytest.mark.browser                                             # collected only with --e2e
ORDER = ["~/work/billing", "~/work/shop-api", "~/work/docs-site", "~/work/Notes", "~" + LONG[len("/home/user"):],
         "~/work/kiln", "~/work/notes", "~/work/old-ledger-tools", "~/work/orbit", "~/work/quill", "~/work/relay",
         "~/work/sprout", "~/work/team-ledger-api", "~/work/tundra", "~/work/zephyr"]  # most sessions first, then path
TABLE = """(() => { const t = document.querySelector('.panel-new .folders');
  const body = t.querySelector(':scope > .list-body'), more = t.querySelector(':scope > .list-more');
  const b = body.getBoundingClientRect(), whole = (r) => { const q = r.getBoundingClientRect();
    return !r.hidden && q.top >= b.top - 0.5 && q.bottom <= b.bottom + 0.5; };
  const chosen = t.querySelector('.folder.chosen');
  return { shown: [...body.children].filter(whole).map((r) => r.querySelector('.path').textContent),
    hint: more.hidden ? null : more.textContent, chosen: chosen ? chosen.querySelector('.path').textContent : null,
    chosenIn: chosen ? whole(chosen) : null, box: document.querySelector('.other-box').classList.contains('chosen'),
    active: (e => e.id || e.className)(document.activeElement) }; })()"""  # the table as the person sees it
BLOCKS = """(() => { const q = (s) => [...document.querySelectorAll(s)];
  const rules = q('.panel-new > .rule'), heads = q('.panel-new > .field-head');
  const r = (e) => e.getBoundingClientRect(), cs = (e) => getComputedStyle(e);
  const block = (rule, head, box) => ({ gap: r(head).top - r(rule).bottom,
    head: [r(head).height, cs(head).padding, cs(head).color], under: r(box).top - r(head).bottom,
    box: [r(box).height, cs(box).borderTopWidth, cs(box).borderTopColor, cs(box).borderBottomLeftRadius,
          cs(box).paddingLeft, cs(box).paddingRight] });
  return { other: block(rules[0], heads[1], document.querySelector('.other-box')),
    prompt: block(rules[1], heads[2], document.querySelector('.prompt-box')),
    words: heads.map((h) => h.innerText.replace(/\\s+/g, ' ').trim()),
    rules: rules.map((e) => [cs(e).marginTop, cs(e).borderTopWidth, e.className]),
    order: [...document.querySelector('.panel-new').children].map((e) => e.className.split(' ')[0]) }; })()"""
CENTRE = ("(r => [r.left + r.width / 2, r.top + r.height / 2])"
          "(document.querySelector('.panel-new .folders > .list-body').getBoundingClientRect())")  # the wheel's place
COMMAND = ("fetch('command', {{method: 'POST', headers: {{'Content-Type': 'application/json'}}, "
           "body: JSON.stringify({{name: {!r}, args: {}}})}}).then((r) => r.json())")  # what a click would send


async def table(page) -> dict:
    """The table as drawn, once the page laid it out."""
    await page.eval("new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(() => r(1))))")  # drawn
    return await page.eval(TABLE)                                            # what is shown


async def keys(person, key: str, times: int) -> None:
    """`key` pressed `times` times."""
    for _ in range(times):                                                   # one at a time
        await person.key(key)                                                # through the page


async def scrolling(person, seen: dict) -> None:
    """Six rows and the hint; one notch down and up; ↓ through the table, then to the field and back."""
    page = person.page                                                       # the page
    seen["start"] = await table(page)                                        # as opened: the first row chosen
    x, y = await page.eval(CENTRE)                                           # over the rows
    await page.wheel(x, y, 100)                                              # one notch down
    seen["down"] = await table(page)
    await page.wheel(x, y, -100)                                             # and up
    seen["up"] = await table(page)
    await keys(person, "ArrowDown", 7)                                       # the eighth row
    seen["eighth"] = await table(page)
    await keys(person, "ArrowDown", 7)                                       # the last row
    seen["last"] = await table(page)
    await person.key("ArrowDown")                                            # past it: the field
    seen["field"] = await table(page)
    await person.key("ArrowUp")                                              # and back
    seen["back"] = await table(page)


async def choosing(person, seen: dict) -> None:
    """A click on the field, then on a row of the table."""
    page = person.page                                                       # the page
    await click(person, ".other-folder")                                     # the field
    seen["click-field"] = await table(page)
    await click(person, ".panel-new .folders .folder", ORDER[13])            # a shown row
    seen["click-row"] = await table(page)


async def checks(person, app) -> dict:
    """The panel opened at 1440×900, round corners: the table, the arrows, the clicks, the block's measures."""
    page, seen = person.page, {}                                             # the page; what was found
    await page.viewport(1440, 900)                                           # the drawn window's size
    await page.eval(COMMAND.format("corners", '{value: "round"}'))           # a radius to compare
    await until(page, "window.__ade.state().settings.values.corners === 'round'")
    await until(page, f"window.__ade.state().panels.folders.length === {len(ORDER)}")  # the scene's rows listed
    await page.eval("(document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'new'})), 1)")  # `+`
    await until(page, "!!document.querySelector('.panel-new .other-box')")   # open
    await asyncio.sleep(0.3)                                                 # laid out
    await person.shot("panel-table")
    await scrolling(person, seen)
    await choosing(person, seen)
    seen["blocks"] = await page.eval(BLOCKS)                                 # the two blocks' measures
    await page.eval(COMMAND.format("corners", '{value: "square"}'))         # as it was
    return seen                                                              # for the assertions


def test_the_folder_table_scrolls_and_another_folder_is_a_block_of_its_own(tmp_path, request):
    """The folder table scrolls; «Another folder» is a block of its own."""
    seen = run_pair(tmp_path, request, ("folders",), checks)                 # one run
    # Catches: a table that grows with every folder, or one that clips with no `… n more`.
    assert seen["start"] == {"shown": ORDER[:6], "hint": "… 9 more", "chosen": ORDER[0], "chosenIn": True,
                             "box": False, "active": "new-first-prompt"}
    # Catches: a table the wheel does not turn, or turns by more than one row a notch.
    assert (seen["down"]["shown"], seen["down"]["hint"]) == (ORDER[1:7], "… 8 more")
    assert (seen["up"]["shown"], seen["up"]["hint"]) == (ORDER[:6], "… 9 more")
    # Catches: ↓ choosing a row that stays hidden below the list's edge.
    assert (seen["eighth"]["chosen"], seen["eighth"]["chosenIn"]) == (ORDER[7], True)
    assert (seen["last"]["chosen"], seen["last"]["chosenIn"], seen["last"]["hint"]) == (ORDER[14], True, None)
    # Catches: «another folder» still the table's last row, or ↓ from the last row going nowhere.
    assert (seen["field"]["chosen"], seen["field"]["box"], seen["field"]["active"]) == (None, True, "other-folder")
    # Catches: ↑ from the field leaving the keys in it while a row of the table is chosen (typing would go there).
    assert seen["back"] == {**seen["last"], "box": False, "active": "new-first-prompt"}
    # Catches: a row and the field lit together.
    assert (seen["click-field"]["chosen"], seen["click-field"]["box"]) == (None, True)
    assert (seen["click-row"]["chosen"], seen["click-row"]["box"]) == (ORDER[13], False)
    blocks = seen["blocks"]                                                  # the two blocks
    # Catches: the field's block drawn at other measures than «First prompt»'s (rule 16, head 24
    # with 12 px sides in the dim colour, the box 40 high right under it, a 1 px dim line, the corner, 12 px sides).
    shape = lambda b: {**b, "box": b["box"][:2] + b["box"][3:]}              # the measures, not the line's colour:
    assert shape(blocks["other"]) == shape(blocks["prompt"])                 # the prompt has the keys (accent.css)
    assert blocks["other"]["gap"] == 16 and blocks["other"]["under"] == 0
    assert blocks["other"]["head"][:2] == [24, "0px 12px"] and blocks["other"]["box"][0:2] == [40, "1px"]
    assert blocks["other"]["box"][3] != "0px" and blocks["other"]["box"][4:] == ["12px", "12px"]
    assert blocks["words"] == ["Folder open sessions", "Another folder a name or a path, or browse",  # the dialog
                                                                             # (its words)
                               "First prompt optional"]
    assert [rule[:2] for rule in blocks["rules"]] == [["16px", "1px"]] * 3
    # Catches: the blocks out of their drawn order (the field's block between the table and the prompt).
    assert blocks["order"][:9] == ["field-head", "folders", "rule", "field-head", "other-box", "folder-said",
                                   "folder-note", "folder-list", "rule"]     # the dim line under the box, the
                                                                             # dialog's words under it
