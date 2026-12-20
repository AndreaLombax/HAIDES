"""The selection follows the conversation, seen on the page: headless Chrome on the fake app with the
scene `bring`. `MOVES`, an interactive row, is selected with the Diff tab shown and `notes.txt` open in the file
pane; a `restart` of `SLASH_BG` lists it as the background row `MOVES_BG` (what `/bg` typed in the other terminal
gives). The selection moves to `MOVES_BG` at the place `MOVES` had, the tab and the file stay, and its terminal is
attached. No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_bring_follows_page.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command                                      # a command as a click sends it
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.bring import MOVES, MOVES_BG, SLASH_BG               # the row, its new key, the trigger

pytestmark = pytest.mark.browser                                             # collected only with --e2e
FACTS = """(() => { const s = window.__ade.state(), t = s.terminal, pane = document.getElementById('filepane');
  return {selected: s.view.selected, tab: s.view.tab, file: s.view.file, panel: s.panels.file && s.panels.file.path,
          place: s.rows.findIndex((r) => r.key === s.view.selected), kind: t.kind, session: t.session,
          card: t.card && t.card.kind, filepane: !pane.hidden && getComputedStyle(pane).display !== 'none',
          drawn: pane.innerText.includes('notes.txt')}; })()"""           # what the page shows


async def checks(person, _app) -> dict:
    """`MOVES` selected with the Diff tab and a file; then `/bg` there; what the page shows before and after."""
    page, seen = person.page, {}                                             # the page; what was found
    await unfolded(person)                                                   # the manager, the focus in the list
    await command(page, "select", {"session": MOVES})                        # as an arrow selects it
    await until(page, "(c => c && c.kind === 'elsewhere')(window.__ade.state().terminal.card)")
    await command(page, "tab", {"tab": "diff"})                              # the Diff tab
    await command(page, "open-file", {"path": "notes.txt"})                  # a file open
    await until(page, "document.getElementById('filepane').innerText.includes('notes.txt')")
    seen["before"] = await page.eval(FACTS)                                  # selected, Diff, the file
    await person.shot("bring-follows-01-before")
    await command(page, "restart", {"session": SLASH_BG})                    # `/bg` typed in the other terminal
    await until(page, f"window.__ade.state().view.selected === {json.dumps(MOVES_BG)}", 10.0)  # followed
    seen["followed"] = await page.eval(FACTS)                                # at once
    await until(page, "(t => t.kind === 'attach' && t.alive && !t.card)(window.__ade.state().terminal)", 10.0)
    seen["attached"] = await page.eval(FACTS)                                # then attached
    await person.shot("bring-follows-02-after")
    return seen                                                              # for the assertions


def test_the_selection_follows_the_conversation_with_its_tab_and_its_file(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("bring",), checks)                   # the scene
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    before, followed, attached = seen["before"], seen["followed"], seen["attached"]  # the three moments
    assert (before["selected"], before["tab"], before["file"], before["card"]) == (MOVES, "diff", "notes.txt", "elsewhere")
    # Catches: after `/bg` the selection left on a key no longer listed, or moved with the file closed, the tab
    # returned to Session, the file pane emptied, or the row drawn at another place.
    assert (followed["selected"], followed["tab"], followed["file"], followed["panel"]) == (
        MOVES_BG, "diff", "notes.txt", "notes.txt")
    assert followed["place"] == before["place"] and followed["filepane"] and followed["drawn"]
    # Catches: the row followed and never attached (as after an arrow's select it is).
    assert (attached["kind"], attached["session"], attached["selected"]) == ("attach", MOVES_BG, MOVES_BG)
    assert attached["file"] == "notes.txt" and attached["drawn"]             # the file still open
