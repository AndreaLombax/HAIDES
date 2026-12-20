"""The command line in its place (in the person's words: «"claude --bg ·
<its folder> · edits in place" isn't in place with the other text, visually»). On the fake app with
the scene `folders` in headless Chrome: on a row of its own under the buttons, at the column's
width, its text 12 px in (with the model and the effort it no longer fits beside them), one line always, with a short
folder and with the long one (at 1440×900 and at 1280×800); the long folder's middle cut with «…», the line's first
and last parts and the folder's first segment whole (its last one is longer than the room left); the whole line in its
hint and in `data-line`. No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_launch_line.py [--shots DIR]
"""
import asyncio                                                               # pauses

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.folders import LONG                                  # the scene's long folder (made up)

pytestmark = pytest.mark.browser                                             # collected only with --e2e
LONG_SHOWN = "~" + LONG[len("/home/user"):]                                  # as the person reads it
LINE = """(() => { const el = document.querySelector('.panel-new > .launch-line');
  const start = document.querySelector('.panel-new > .act.start'), cancel = document.querySelector('.panel-new > .act.cancel');
  const text = (e) => { const r = document.createRange(); r.selectNodeContents(e); return r.getBoundingClientRect(); };
  const box = el.getBoundingClientRect(), column = document.querySelector('.panel-new').getBoundingClientRect();
  const lines = (e) => { const r = document.createRange(); r.selectNodeContents(e); return r.getClientRects().length; };
  return { text: el.textContent, data: el.dataset.line, hint: el.title, lines: lines(el), fits: el.scrollWidth <= el.clientWidth,
    base: [text(start).bottom, text(cancel).bottom].map((v) => Math.round(v * 2) / 2),
    under: box.top >= Math.max(start.getBoundingClientRect().bottom, cancel.getBoundingClientRect().bottom),
    row: [box.left === column.left, box.width === column.width], left: Math.round(text(el).left - column.left),
    dims: document.querySelectorAll('.panel-new > .dim').length }; })()"""


async def line(page) -> dict:
    """The command line as drawn, once laid out."""
    await page.eval("new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(() => r(1))))")  # drawn
    return await page.eval(LINE)                                             # measured


async def checks(person, app) -> dict:
    """The short folder, then the long one, at 1440×900 then 1280×800."""
    page, seen = person.page, {}                                             # the page; what was found
    await page.viewport(1440, 900)                                           # the drawn window's size
    await until(page, "window.__ade.state().panels.folders.length === 15")   # the scene's rows listed
    await page.eval("(document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'new'})), 1)")  # `+`
    await until(page, "!!document.querySelector('.panel-new .launch-line')")  # open
    await asyncio.sleep(0.3)                                                 # laid out
    seen["short"] = await line(page)                                         # `~/work/billing`, the first row
    for _ in range(4):                                                       # down to the long folder's row
        await person.key("ArrowDown")
    seen["long"] = await line(page)
    await person.shot("launch-line-long")
    await page.viewport(1280, 800)                                           # narrower
    await asyncio.sleep(0.4)                                                 # laid out again
    seen["long-1280"] = await line(page)
    return seen                                                              # for the assertions


def test_the_command_line_in_its_place(tmp_path, request):
    """The command line in its place."""
    seen = run_pair(tmp_path, request, ("folders",), checks)                 # one run
    whole = f"claude --bg · {LONG_SHOWN} · edits in place"                # the long line, whole (nothing chosen: auto)
    short = seen["short"]                                                    # the short folder
    # Catches: the line not on its own row under the buttons at the column's width, its text not 12 px in,
    # or on two lines.
    assert short["text"] == short["data"] == short["hint"] == "claude --bg · ~/work/billing · edits in place"
    assert short["lines"] == 1 and short["fits"] and short["left"] == 12     # one line, 12 px in from the left
    assert short["under"] and short["row"] == [True, True] and short["dims"] == 0  # its own row, the column's width
    assert short["base"][0] == short["base"][1]                              # the two buttons on one baseline
    for name in ("long", "long-1280"):                                       # both window sizes
        cut = seen[name]                                                     # the long folder
        # Catches: the long line wrapping onto two lines, off its row, or overflowing.
        assert cut["lines"] == 1 and cut["fits"] and cut["under"] and cut["left"] == 12, (name, cut)
        # Catches: the whole line lost (the interlock reads it from `data-line`), or no hint holding it.
        assert cut["data"] == cut["hint"] == whole, (name, cut)
        # Catches: the line's own parts cut, or the folder cut elsewhere than in its middle.
        assert cut["text"].startswith("claude --bg · ~/") and "…" in cut["text"], (name, cut)  # its first segment
        assert cut["text"].endswith("-at-the-end · edits in place"), (name, cut)  # its end
        head, tail = cut["text"].split("…")                                  # the two kept ends
        assert whole.startswith(head) and whole.endswith(tail) and len(cut["text"]) < len(whole), (name, cut)
