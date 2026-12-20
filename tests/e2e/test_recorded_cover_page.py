"""The cover on the page: headless Chrome on the fake app with the scene `recorded`. A lost row and a
listed row that is not running each show, above the `asleep` card's title and line, their conversation's last lines,
dim (the person's prompt after `> `, the answers' text; no tool call, result, thinking or system line); a running row
shows none, and the cover goes when another row is selected. No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_recorded_cover_page.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command                                      # a command as a click sends it
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.recorded import DONE, LOST_BG, WORKS                 # the scene's rows

pytestmark = pytest.mark.browser                                             # collected only with --e2e
COVER = """(() => { const c = document.querySelector('.pane-card-cover'), t = document.querySelector('.pane-card-title');
  const card = window.__ade.state().terminal.card; const shown = !!c && !c.hidden && getComputedStyle(c).display !== 'none';
  return {card: card && card.kind, pushed: window.__ade.state().panels.cover, shown, text: shown ? c.innerText : null,
          above: shown ? c.getBoundingClientRect().bottom <= t.getBoundingClientRect().top + 0.5 : null,
          dim: shown ? getComputedStyle(c).color === getComputedStyle(document.querySelector('.pane-card-line')).color
                     : null}; })()"""                                         # the cover as pushed and drawn


async def checks(person, _app) -> dict:
    """An arrow onto the lost row, onto the listed row that is not running, then onto the running row."""
    page, seen = person.page, {}                                             # the page; what was found
    await unfolded(person)                                                   # the manager, the focus in the list
    await until(page, "window.__ade.state().rows.filter((r) => r.recorded).length === 2", 15.0)  # both drawn
    for key in (LOST_BG, DONE):                                              # asleep: lost, and not running
        await command(page, "select", {"session": key})                      # as an arrow selects it
        await until(page, "(s => s.terminal.card && s.terminal.card.kind === 'asleep' && s.panels.cover.length)"
                          "(window.__ade.state())")                         # its card and its cover
        seen[key] = await page.eval(COVER)                                   # as drawn
        await person.shot(f"recorded-05-cover-{key}")
    await command(page, "select", {"session": WORKS})                        # a running row
    await until(page, "(t => t.kind === 'attach' && t.alive && !t.card)(window.__ade.state().terminal)", 15.0)
    seen[WORKS] = await page.eval(COVER)                                     # no cover
    return seen                                                              # for the assertions


def test_a_sleeping_row_shows_its_last_lines_and_a_running_row_none(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("recorded",), checks)                # the scene
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    lines = ["> made-up question about the parser", "", "made-up answer, first line", "made-up answer, second line",
             "", "made-up last words of the session"]                       # what the scene's conversation said
    # Catches: a sleeping session shown with nothing of what it was doing, a tool call, a result, a thinking block or
    # a system line shown, or the cover drawn under the card's line or in another colour than the card's lines.
    for key in (LOST_BG, DONE):                                              # a lost row; a listed row not running
        assert seen[key]["card"] == "asleep" and seen[key]["pushed"] == lines and seen[key]["shown"]
        assert "never shown" not in seen[key]["text"] and "made-up last words of the session" in seen[key]["text"]
        assert seen[key]["above"] and seen[key]["dim"]
    # Catches: a cover left on screen for the next row, or one read for a running row.
    assert seen[WORKS] == {"card": None, "pushed": [], "shown": False, "text": None, "above": None, "dim": None}
