"""H6 (task p9c2e1): air between the terminals' rows (the person, 9 December: «the claude usage bars are too close to
the auto mode label and other things»: Claude Code's own rows, with no space between them), in headless Chrome on the
fake app with the scene `whole`, the guide attached. No session is started.

1. The session's widget takes `lineHeight` 1.15 (`js/term_look`'s one constant); the Shell tab's widget draws its
   rows at the same pitch (its rows' height over their count equals the session's within 0.01 px: the same font and
   size, so the same factor).
2. A box written into the session's widget (`┌──┐`, `│  │`, `└──┘`, through the widget's own `write`, the path the
   pty's bytes take) is drawn joined at 1:1: down its left side, from the middle of the top row to the middle of the
   bottom row, every pixel row of the line's column differs from the ground (no gap where two rows meet). The WebGL
   renderer draws box-drawing characters as its own glyphs, which fill the taller cell. The picture
   `term-rows-box.png` is saved.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_term_rows.py [--shots DIR]
"""
import asyncio                                                               # pauses
import base64                                                                # the capture
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import CTRL                                               # modifier bits
from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome
from tests.e2e.peek_page import attach_guide                                 # the guide attached
from tests.e2e.shell_tab_page import SHELL_TAB, TAB_RUNNING, click           # the Shell tab
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
BOX = "\\x1b[2J\\x1b[H┌──┐\\r\\n│  │\\r\\n│  │\\r\\n└──┘"                    # a box at the top left, the screen cleared
PITCH = """((sel, lines) => { const s = document.querySelector(`${sel} .xterm-screen`).getBoundingClientRect();
  return Math.round(s.height / lines * 1000) / 1000; })"""                  # one row's height
GAPS = """(async (png, box, cell, bg) => { const img = new Image(); img.src = 'data:image/png;base64,' + png;
  await img.decode(); const cv = new OffscreenCanvas(img.width, img.height), cx = cv.getContext('2d'); cx.drawImage(img, 0, 0);
  const x = Math.floor(cell.x - box.x + cell.w / 2), y0 = Math.floor(cell.y - box.y + cell.h * 0.5);
  const y1 = Math.floor(cell.y - box.y + cell.h * 3.5), d = cx.getImageData(x - 1, y0, 3, y1 - y0).data, empty = [];
  for (let row = 0; row < y1 - y0; row += 1) { let far = 0; for (let col = 0; col < 3; col += 1) for (let i = 0; i < 3; i += 1)
    far = Math.max(far, Math.abs(d[(row * 3 + col) * 4 + i] - bg[i])); if (far < 40) empty.push(y0 + row); }
  return {rows: y1 - y0, empty}; })"""                                       # pixel rows of the line's column at the ground


async def rows(person, _app) -> dict:
    """The two widgets' pitch; the box written and captured."""
    page, seen = person.page, {}                                             # the page; the values
    await page.viewport(1440, 900)                                           # the drawn window's size
    await attach_guide(page)                                                 # the session alone, attached
    seen["option"] = await page.eval("window.__ade.widget().options.lineHeight")  # 1
    seen["term"] = await page.eval(f"{PITCH}('#term', window.__ade.size().rows)")
    await page.eval(f"(window.__ade.widget().write('{BOX}'), 1)"); await asyncio.sleep(0.6)  # 2: the box drawn
    cell = await page.eval("window.__ade.cell()")                            # the grid's origin and cell
    box = {"x": cell["x"], "y": cell["y"], "width": cell["w"] * 6, "height": cell["h"] * 5, "scale": 1}  # around it
    await page.eval("new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(() => r(1))))")
    shot = await page.send("Page.captureScreenshot", {"format": "png", "clip": box}, timeout=60)
    png = shot["data"] if isinstance(shot["data"], str) else base64.b64encode(shot["data"]).decode()
    (person.dir / "term-rows-box.png").write_bytes(base64.b64decode(png))  # the picture, 1:1
    bg = await page.eval("(h => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16)))"
                         "(window.__ade.state().settings.ansi.background)")  # the palette's ground
    seen["box"] = await page.eval(f"{GAPS}({json.dumps(png)}, {json.dumps(box)}, {json.dumps(cell)}, {json.dumps(bg)})")
    seen["cell"] = cell                                                      # for the message
    await page.eval("(window.__ade.widget().write('\\x1b[2J\\x1b[H'), 1)")   # cleared again
    await person.key("q", CTRL); await asyncio.sleep(0.6)                    # the manager: the line and its tabs
    await click(person, SHELL_TAB); await until(page, TAB_RUNNING, 20.0); await asyncio.sleep(1.0)  # the Shell tab
    seen["shell"] = await page.eval(f"{PITCH}('#shell-tab', window.__ade.shellTabScreen().split('\\n').length)")
    return seen                                                              # for the assertions


def test_both_terminals_take_line_height_1_15_and_boxes_stay_joined(tmp_path, request):
    """H6: every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("whole",), rows)                     # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: the session's widget left at xterm's 1.0 (Claude Code's rows touching), or another factor.
    assert seen["option"] == 1.15, seen
    # Catches: the Shell tab's widget left at 1.0 while the session's took 1.15 (two constants, not one).
    assert abs(seen["shell"] - seen["term"]) <= 0.01, seen
    # Catches: box-drawing glyphs drawn as the font's (a gap at each row's join), or nothing drawn at all.
    assert seen["box"]["rows"] > 30 and seen["box"]["empty"] == [], seen["box"]
