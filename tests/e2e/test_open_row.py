"""The clicked row in Files and Artifacts takes the selected look (the person: «we do not have highlight on file click
(nor artifact …)»), in headless Chrome on the fake app, scene `whole`, the guide attached. No session is started.

O1. A file clicked in the tree: its row drawn as a selected session's row (the raised band, the accent's marker with
    its aura); another file clicked: the look moves to it; a folder's row never takes it; the file pane closed: no row.
O2. A page clicked in Artifacts: its row takes the look, and `open-link` is sent once, as before.
O3. «Coloured labels» on: the open file's row is the inverse block with no marker.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_open_row.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.look_a_page import guide_in_list                              # the guide attached, the list's keys
from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome
from tests.e2e.pane_page import SENT, command                                # what the page sends; a command
from tests.e2e.test_quiet_colours import ROLE                                # a role variable as the page draws it
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
OPEN = """(() => [...document.querySelectorAll('#files .open-row, #artifacts .open-row')].map((e) => {
  const c = getComputedStyle(e); return [e.dataset.path || e.dataset.url, c.backgroundColor, c.boxShadow]; }))()"""
CLICK = "((sel) => (document.querySelector(sel).click(), 1))"               # a click on a row, as a press sends it


async def checks(person, _app) -> dict:
    """O1, O2, O3 in order."""
    page, seen = person.page, {}                                             # page 1; what was found
    await guide_in_list(person)                                              # the guide attached
    seen["roles"] = {n: await page.eval(f"{ROLE}({n!r})") for n in ("raised", "accent", "text")}
    await page.eval(f"{CLICK}('#files .tree-line[data-path=\"README.md\"]')")  # a file
    seen["first"] = await until(page, f"(o => o.length && o)({OPEN})")       # its row
    await page.eval(f"{CLICK}('#files .tree-line.dir[data-path=\"docs\"]')")  # a folder, opened
    await until(page, "!!document.querySelector('#files .tree-line[data-path=\"docs/style.md\"]')", 10)
    seen["folder"] = await page.eval(OPEN)                                   # still the file's row only
    await page.eval(f"{CLICK}('#files .tree-line[data-path=\"docs/style.md\"]')")  # another file
    seen["second"] = await until(page, f"(o => o.length && o[0][0] === 'docs/style.md' && o)({OPEN})")
    await command(page, "close-file")                                        # the file pane closed
    seen["closed"] = await until(page, f"(o => o.length === 0 && 'none')({OPEN})")
    await page.eval(SENT)                                                    # what the page sends from here
    url = await page.eval("document.querySelector('#artifacts .page').dataset.url")  # the first page
    await page.eval(f"{CLICK}('#artifacts .page')")                          # clicked
    seen["page"] = await until(page, f"(o => o.length && o)({OPEN})")        # its row
    seen["sent"] = await until(page, "(s => s.length && s)((window.__sent || []).filter((c) => c === 'open-link'))")
    seen["url"] = url
    await page.eval(f"{CLICK}('#files .tree-line[data-path=\"README.md\"]')")  # a file again
    await command(page, "colours", {"value": "coloured"})                    # «Coloured labels» on
    seen["coloured"] = await until(page, "document.documentElement.dataset.colours === 'coloured' && "
                                         f"(o => o.find((r) => r[0] === 'README.md'))({OPEN})")
    return seen                                                              # for the assertions


def test_the_clicked_row_takes_the_selected_look(tmp_path, request):
    """O1-O3."""
    seen = run_pair(tmp_path, request, ("whole",), checks)                   # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    role = seen["roles"]                                                     # the roles
    look = lambda path: [path, role["raised"], seen["first"][0][2]]          # a row with the selected look
    # Catches: no look on the open file's row, or a marker in another colour than the accent.
    assert seen["first"] == [look("README.md")] and seen["first"][0][2].startswith(f"{role['accent']} 2px 0px 0px 0px inset, ")
    # Catches: a folder's row taking the look, or the look kept on the file no longer shown.
    assert (seen["folder"], seen["second"], seen["closed"]) == ([look("README.md")], [look("docs/style.md")], "none")
    # Catches: the page clicked not marked, or the click no longer opening it once.
    assert seen["page"] == [[seen["url"], role["raised"], seen["first"][0][2]]]
    assert seen["sent"] == ["open-link"]                                     # sent once
    # Catches: the quiet look's marker drawn over «Coloured labels»' inverse block.
    assert seen["coloured"] == ["README.md", role["text"], "none"]
