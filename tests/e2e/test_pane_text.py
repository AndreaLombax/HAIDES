"""The window's labels are not text, in headless Chrome on the fake
app with the scene `whole`: the computed `user-select` is `none` on the Sessions label, «n need you», a row's name,
the tabs, the top line's name, a section head and the key menu, and `text` on a diff line and on a card. No session is
started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_pane_text.py [--shots DIR]
"""
import json                                                                  # values written into page scripts

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command                                      # a command, as a click sends it
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
GUIDE, ELSEWHERE = "0000000d", "sid:00000000-0000-4000-8000-000000000011"    # a diff; the interactive row
LABELS = {                                                                   # what is no text → its selector
    "sessions label": ".label-sessions", "need you": ".label-need", "row name": "#sessions .row .name",
    "tab": "#tab-row .tab", "line name": "#tab-row .tab-session .tab-text", "section head": "#files .section-head",
    "key menu": "#keymenu .menu-keys",
}
SELECT = "(s => (e => e && getComputedStyle(e).userSelect)(document.querySelector(s)))"  # one element's value


async def checks(person, app) -> dict:
    """Each label's value; a diff line's; a card's."""
    page, seen = person.page, {}                                             # the page; what was found
    await unfolded(person, GUIDE)                                            # the guide: its diff
    for name, selector in LABELS.items():                                    # each label
        seen[name] = await page.eval(f"{SELECT}({json.dumps(selector)})")    # its computed value
    await command(page, "tab", {"tab": "diff"})                              # the Diff tab
    await command(page, "diff-unfold", {"path": "docs/style.md", "unfolded": True})  # a file unfolded (as
                                                                             # every file is folded at first)
    await until(page, "document.querySelectorAll('#diff-tab .dline').length > 0", 15.0)  # its lines drawn
    seen["diff line"] = await page.eval(f"{SELECT}('#diff-tab .dline')")     # a line of a file
    await command(page, "tab", {"tab": "session"})                           # back
    await command(page, "select", {"session": ELSEWHERE, "now": True})       # a card
    await until(page, "(c => c && c.kind === 'elsewhere')(window.__ade.state().terminal.card)")
    seen["card"] = await page.eval(f"{SELECT}('.pane-card')")                # its words
    return seen                                                              # for the assertions


def test_the_windows_labels_are_not_text_and_text_stays_selectable(tmp_path, request):
    """`none` on the labels, `text` on a diff line and a card."""
    seen = run_pair(tmp_path, request, ("whole",), checks)                   # one run
    # Catches: a drag or a double click on a label, a row, a tab or the key menu selecting it as text.
    assert {name: seen[name] for name in LABELS} == {name: "none" for name in LABELS}, seen
    # Catches: a file's lines or a card made unselectable along with the labels (they are text to copy).
    assert (seen["diff line"], seen["card"]) == ("text", "text"), seen
