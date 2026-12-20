"""The new-session panel's past conversations, in headless Chrome at 1440×900 on the fake app with the scene `resume`:
the chosen folder's conversations under the start, newest first, the hidden one marked, the refused one counted in the
dim line; another folder chosen asks again; a press on a row sends one `resume` with that id and that folder, the
panel closes and the conversation's row is in the list, selected and attached; a hidden one's pick restores it (the
history's path); ↓ from the prompt enters the rows and ↑ leaves them. No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_resume.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import settle                                       # a pause
from tests.e2e.test_edit_mode import SENT, TAKE                              # every command and its arguments
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.resume import BOOKS, GARDEN, KEPT, LINKED, NEW, OLD, PAST, TWICE  # the scene's conversations

pytestmark = pytest.mark.browser                                             # collected only with --e2e
ROWS = """[...document.querySelectorAll('#panel .panel-resume .history-row')].map((r) => [r.dataset.sid,
  r.querySelector('.history-line').innerText.replace(/\\s+/g, ' ').trim(), r.querySelector('.history-sub').textContent,
  r.querySelector('.history-acts').textContent, r.classList.contains('chosen')])"""  # each row as drawn
BLOCK = """(b => b ? [!b.hidden, [...b.querySelectorAll('.field-head > *')].map((e) => e.textContent),
  (n => n.hidden ? null : n.textContent)(b.querySelector('.resume-note'))] : null)(
  document.querySelector('#panel .panel-resume'))"""                        # drawn, its head, its dim line
OPEN_NEW = "(document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'new'})), 1)"  # `+`
FOCUS = "(a => a ? a.className : null)(document.activeElement)"              # where the keys go
SELECTED = """(s => { const r = s.rows.find((x) => x.key === s.view.selected); return r ? [r.key, r.session_id,
  s.terminal.kind] : [s.view.selected, null, s.terminal.kind]; })(window.__ade.state())"""  # the selection, as pushed
SIDS = f"{ROWS}.map((r) => r[0])"                                            # the rows' conversations


async def open_panel(page, first: str) -> None:
    """`+`: the panel, its past conversations answered, the first one `first`."""
    await page.eval(OPEN_NEW)                                                # opened
    await until(page, f"({SIDS})[0] === {json.dumps(first)}", 10.0)          # answered


async def press_row(page, sid: str) -> None:
    """A press on the row of `sid`."""
    await page.eval(f"document.querySelector('#panel .panel-resume .history-row[data-sid=\"{sid}\"]').click()")


async def checks(person, _app) -> dict:
    """Listed, another folder, back; a press resumes; a hidden one's press restores; ↓ ↑ through the rows."""
    page, seen = person.page, {}                                             # the page; what was found
    await unfolded(person)                                                   # the manager, 1440×900
    await page.eval(SENT)                                                    # every command and its arguments
    await open_panel(page, NEW)                                              # the garden first (two rows there)
    seen["block"], seen["rows"] = await page.eval(BLOCK), await page.eval(ROWS)
    await person.shot("resume-01-garden")
    await person.key("ArrowDown")                                            # the table's next folder: the books
    await until(page, f"JSON.stringify({SIDS}) === {json.dumps(json.dumps([PAST]))}", 10.0)
    seen["books"] = [await page.eval(ROWS), await page.eval(BLOCK)]
    await person.shot("resume-02-books")
    await person.key("ArrowUp")                                              # the garden again
    await until(page, f"({SIDS}).length === 5", 10.0)
    await page.eval(TAKE)                                                    # nothing recorded before the press
    await press_row(page, TWICE)                                             # resume it
    await until(page, "document.getElementById('panel').hidden", 15.0)      # the panel closes once it is listed
    await until(page, f"({SELECTED})[1] === {json.dumps(TWICE)}", 10.0)      # its row selected
    seen["pick"] = [[c for c in await page.eval(TAKE) if c[0] in ("resume", "restore", "start")],
                    await page.eval(SELECTED)]                               # what was sent; the selection
    await until(page, f"({SELECTED})[2] === 'attach'", 10.0)                 # attached
    await open_panel(page, NEW)                                              # again: the resumed one is held now
    seen["after"] = await page.eval(SIDS)
    await page.eval(TAKE)
    await press_row(page, KEPT)                                              # the hidden one
    await until(page, "document.getElementById('panel').hidden", 15.0)
    await until(page, f"({SELECTED})[1] === {json.dumps(KEPT)}", 15.0)       # restored, then woken: its row selected
    seen["kept"] = [c for c in await page.eval(TAKE) if c[0] in ("resume", "restore", "start")]
    seen["keys"] = await keys(person)                                        # ↓ ↑ through the rows
    return seen


async def keys(person) -> list:
    """«Another folder» typed `~/garden` (the home's spelling); ↓ to the prompt, ↓ into the rows, ↓ the second, ↑ ↑
    back to the prompt; Esc in the rows closes the panel."""
    page = person.page                                                       # the page
    await open_panel(page, NEW)                                              # the panel
    await page.eval("document.querySelector('.other-folder').focus()")       # the field chosen
    await person.type("~/garden")                                            # a whole folder, through the home's link
    await until(page, f"({SIDS})[0] === {json.dumps(NEW)}", 10.0)            # asked for the typed folder
    got = []                                                                 # where the keys are, step by step
    for n, key in enumerate(("ArrowDown", "ArrowDown", "ArrowDown", "ArrowUp", "ArrowUp")):  # prompt, rows, second,
        await person.key(key); await settle(0.25)                            # first, prompt
        got.append([(await page.eval(FOCUS) or "").split(" ")[0], [r[4] for r in await page.eval(ROWS)].index(True)
                    if True in [r[4] for r in await page.eval(ROWS)] else -1])
        if n == 2:                                                           # the second row highlighted
            await person.shot("resume-03-keys")                              # the panel's chosen rule on it
    await person.key("ArrowDown"); await settle(0.25)                        # into the rows again
    await person.key("Escape"); await settle(0.3)                            # Esc there
    got.append(await page.eval("document.getElementById('panel').hidden"))   # the panel closed
    return got


def test_the_panel_lists_a_folders_past_conversations_and_a_press_resumes_one(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("resume",), checks)                  # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: no block, its words wrong, the refused file not said.
    assert seen["block"] == [True, ["Resume a conversation", "started in this folder"], "1 could not be read"]
    # Catches: a conversation a row holds offered, another folder's, a subagent's, one with no prompt, one listed
    # twice, the link's spelling missed, the order not newest first, the hidden one not marked, a made-up time.
    assert seen["rows"] == [
        [NEW, "4a90d3e7 · garden · 2h ago", "made-up newest question about pruning the apple trees before the frost",
         "↵ resume", False],
        [LINKED, "c2a85e70 · garden · 4h ago", "made-up question asked through the home's link", "↵ resume", False],
        [TWICE, "9d4f6a13 · garden · 5h ago", "made-up question about the greenhouse, moved once", "↵ resume", False],
        [KEPT, "made-up compost notes · garden · 10h ago · hidden", "made-up question about the compost, hidden later",
         "↵ resume", False],
        [OLD, "5e0b7d21 · garden · 11h ago", "made-up question about the watering schedule of the beds", "↵ resume",
         False]]
    # Catches: a block that keeps the last folder's rows; the refused file left unsaid for another folder (nobody can
    # tell which folder it was started in).
    assert seen["books"] == [[[PAST, "3b7e5f92 · books · 1h ago", "made-up question about the ledger's March totals",
                               "↵ resume", False]], [True, ["Resume a conversation", "started in this folder"],
                                                     "1 could not be read"]]
    # Catches: a press that sends another id or folder, two commands, a start, or a row not selected and attached.
    assert seen["pick"][0] == [["resume", {"session_id": TWICE, "folder": GARDEN}]]
    assert seen["pick"][1][1] == TWICE and seen["pick"][1][0].startswith("0000e0")  # the row the resume listed
    # Catches: the resumed conversation offered again while its row runs.
    assert TWICE not in seen["after"] and seen["after"][0] == NEW
    # Catches: a hidden one resumed by a second path instead of the history's restore (the backend decides).
    assert seen["kept"] == [["resume", {"session_id": KEPT, "folder": GARDEN}]]
    # Catches: ↓ that cannot reach the rows from the prompt, ↑ that cannot leave them, or Esc doing anything else.
    assert seen["keys"] == [["first-prompt", -1], ["resume-list", 0], ["resume-list", 1], ["resume-list", 0],
                            ["first-prompt", -1], True]
    assert BOOKS.endswith("/books")                                          # the scene's second folder
