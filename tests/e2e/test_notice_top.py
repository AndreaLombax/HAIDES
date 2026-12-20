"""The notice in the window's top bar's row, in headless Chrome on the fake app with the scene `notice_stack` at 1440×900
(the stand-in of `test_notify_page`: no desktop notification is ever made). No session is started.

N1. In the manager one line stands at y 4, 28 px high, centred on the window (±1), over no tab, no head of the list,
    no control of the line over the session or of the top bar and no mark; a press on a tab still reaches the tab.
N2. Three events in the manager draw ONE line, the newest (a second would cover the tabs).
N3. Folded and in the session alone the line stands at the same place, y 4 and 28 px high, in the top bar's row:
    over the tabs or the terminal never.
N4. A press on the bar beside the line reaches the bar under it (the layer takes no pointer).

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_notice_top.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.notice_page import (BOXES, LINES, PANEL, SCENE, boxes, hit, lines, lines_until, middle, moved,  # the
                                   ready)                                    # notice's shared probes
from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome, the page
from tests.e2e.pane_page import command                                      # a command from the page
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.notice_stack import FIRST, FOURTH, SECOND, THIRD, TURN  # the moving rows

pytestmark = pytest.mark.browser                                             # collected only with --e2e
RECTS = """(() => { const out = []; for (const s of ['.tab', '#sessions .section-head', '#controls .ctl', '#topbar .ctl', '.mark-ctl']) {
  for (const e of document.querySelectorAll(s)) { const r = e.getBoundingClientRect();
    if (r.width > 0 && !e.closest('[hidden]')) out.push([s, r.left, r.top, r.width, r.height]); } } return out; })()"""
TAB_HIT = """(() => { const t = [...document.querySelectorAll('.tab')].find((e) => e.getBoundingClientRect().width > 0);
  const r = t.getBoundingClientRect(), e = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
  return !!e && e.closest('.tab') === t; })()"""                            # a press on the first tab finds it


def overlaps(a: list, b: list) -> bool:
    """Whether the boxes `a` and `b` (left, top, width, height) share any area."""
    return a[0] < b[0] + b[2] and b[0] < a[0] + a[2] and a[1] < b[1] + b[3] and b[1] < a[1] + a[3]


async def margin(person, _app) -> dict:
    """One line in the manager, its neighbours and a press beside it; three events; folded; the session alone."""
    page, seen = person.page, {}                                             # the page; what was found
    await ready(person)                                                      # the manager, the calm row attached
    await moved(page, FIRST, "needs")                                        # one event
    seen["one"] = (await lines_until(page, [FIRST]))[0]                      # its line
    seen["rects"], seen["width"] = await page.eval(RECTS), await page.eval("window.innerWidth")  # what lies around
    seen["tab_hit"] = await page.eval(TAB_HIT)                               # a tab still takes its press
    x, y = middle(seen["one"]["box"])                                        # the line's middle
    seen["beside"] = await hit(page, seen["one"]["box"][0] - 8, y)           # 8 px to its left, in the bar
    seen["on"] = await hit(page, x, y)                                       # the control: the line itself
    await person.shot("notice-top-01-one-line")
    for key in (SECOND, THIRD):                                              # two more
        await moved(page, key, "needs")                                      # each an event
    seen["three"] = await lines_until(page, [THIRD])                         # one line: the newest
    await person.shot("notice-top-02-three-events")
    await lines_until(page, [], 15.0)                                        # gone
    await command(page, "wing", {"wing": "bar", "shown": False})             # folded: no bar
    await command(page, "wing", {"wing": "menu", "shown": False})            # no key menu's wing
    await page.eval("(document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'help'})), 1)")  # the manager kept
    await until(page, f"(b => b.folded && !b.alone && b.tabs && b)({BOXES})")  # folded
    await until(page, f"({PANEL}) === 'help'")                              # the panel open
    await moved(page, FOURTH, "needs")                                       # a line, folded
    seen["folded_line"], seen["folded"] = (await lines_until(page, [FOURTH]))[0], await boxes(page)
    await person.key("Escape")                                               # the session alone
    await until(page, f"(b => b.alone && b)({BOXES})")                       # alone
    await moved(page, TURN, "finished")                                      # a line, alone
    await until(page, f"(l => l.length && l[0].key === {json.dumps(TURN)})({LINES})")  # on top
    seen["alone_line"], seen["alone"] = (await lines(page))[0], await boxes(page)
    return seen                                                              # for the assertions


def test_the_manager_line_stands_in_the_top_margin_over_nothing(tmp_path, request):
    """N1 to N4 in one run."""
    seen = run_pair(tmp_path, request, SCENE, margin)                        # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value
    left, top, width, height = seen["one"]["box"]                            # the manager's line
    # Catches: a line under the tabs (an old place), off the bar's row, or off the window's centre.
    assert top == 4 and height == 28 and abs(left + width / 2 - seen["width"] / 2) <= 1, seen["one"]
    # Catches: a line over a tab, the list's head, a control or the mark, or a tab whose press it takes.
    assert [r for r in seen["rects"] if overlaps(seen["one"]["box"], r[1:])] == [] and seen["tab_hit"] is True
    # Catches: a second or third line stacked over the tabs in the manager.
    assert [line["key"] for line in seen["three"]] == [THIRD]
    # Catches: folded or alone drawn elsewhere than the bar's row (over the tabs, or the terminal).
    tabs = seen["folded"]["tabs"]                                            # folded: the line over the session
    assert seen["folded_line"]["box"][1] == 4 and seen["folded_line"]["box"][3] == 28 and tabs[1] >= 32, (tabs, seen["folded_line"])
    assert seen["alone_line"]["box"][1] == 4 and seen["alone_line"]["box"][3] == 28, seen["alone_line"]
    assert not overlaps(seen["alone_line"]["box"], seen["alone"]["bar_back"]), seen["alone"]  # the way back free
    # Catches: a layer that swallows a press in the bar beside its line.
    assert seen["on"]["notice"] is True and seen["beside"]["notice"] is False and seen["beside"]["id"] == "topbar"
