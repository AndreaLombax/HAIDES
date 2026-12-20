"""A label on the page («Rename should rename the session in the pane»),
in headless Chrome on the fake app with the scene `waits`: after `rename`, the row draws the label in place of
Claude Code's name, its hover holds both names, and the top line (the pane's line) names the label; with the label
given back, Claude Code's name again and the hover as before. No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_rename_label.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.waits import NEW                                     # the calm row on top

pytestmark = pytest.mark.browser                                             # collected only with --e2e
ROW = f"document.querySelector('#sessions .row[data-key=\"{NEW}\"]')"        # NEW's row
DRAWN = f"""(r => ({{name: r.querySelector('.name').textContent, hover: r.title.split('\\n'),
  top: document.querySelector('#tab-row .tab-session .tab-text').textContent.trim()}}))({ROW})"""  # its name, its hover,
                                                                             # and the one line's Session tab (there
                                                                             # is no top line)


async def checks(person, _app) -> dict:
    """The row of NEW selected, renamed, then given its name back; what was drawn each time."""
    page, seen = person.page, {}                                             # the page; what was found
    await unfolded(person, NEW)                                              # NEW selected, the manager shown
    seen["before"] = await page.eval(DRAWN)                                  # Claude Code's name
    seen["rename"] = await command(page, "rename", {"session": NEW, "label": "my parser"})
    await until(page, f"{ROW}.querySelector('.name').textContent === 'my parser'", 5.0)
    await settle(0.3)
    seen["named"] = await page.eval(DRAWN)                                   # the label, both names on hover
    await person.shot("rename-01-label")
    await command(page, "rename", {"session": NEW})                          # no label: the name back
    await until(page, f"{ROW}.querySelector('.name').textContent !== 'my parser'", 5.0)
    await settle(0.3)
    seen["back"] = await page.eval(DRAWN)
    return seen                                                              # for the assertions


def test_a_label_is_drawn_in_the_row_and_the_top_line_and_the_hover_holds_both_names(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("waits",), checks)                   # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    claude_name = "made-up newest finished"                                  # the scene's name of NEW
    assert seen["before"]["name"] == claude_name and seen["before"]["top"] == claude_name
    assert seen["rename"]["ok"] is True
    # Catches: the label kept off the row or the pane's line, or Claude Code's name lost from the hover.
    assert seen["named"]["name"] == "my parser" and seen["named"]["top"] == "my parser"
    assert f"named here «my parser» · Claude Code's name: {claude_name}" in seen["named"]["hover"]
    # Catches: the name not given back, or the hover's line about the label left behind.
    assert seen["back"]["name"] == claude_name and seen["back"]["hover"] == seen["before"]["hover"]
