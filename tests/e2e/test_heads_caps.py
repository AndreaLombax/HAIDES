"""The left bar's section heads in tracked capitals (the person: «distinctive at first sight»; GNOME's rule, a label or
an icon, never both), in headless Chrome on the fake app. No session is started.

L1. (`whole`, quiet labels) Sessions, Files, Artifacts: upper case, letter spacing 0.14 × the font's size (1.82 px at
    13 px), bold, in the text's colour; their words in the page stay `Sessions`, `Files`, `Artifacts`; no drawing in a
    label; «n need you» and the edit tag are not in capitals.
L2. Coloured labels, the bar at 460 px (room for every part of the head: at 360 px the Sessions label's tracking is the
    first thing to give way, before the count): upper case and the same tracking; weight and ink as the coloured
    labels draw them (the ground's ink; Sessions bold, Files and Artifacts normal), on purple, blue and dim.
L3. At zoom 150 in a 1920×1080 window (at 1440×900 the bar stops at 461 px, where the Sessions label's tracking gives
    way first): the tracking follows the text's size, 2.73 px.
L4. (`head_need`, the bar at 240 px, twelve need you) the quiet label whole in capitals, the number whole.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_heads_caps.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import CTRL                                               # modifier bits
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.peek_page import attach_guide                                 # the guide attached
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.test_quiet_colours import ROLE                                # a role variable as the page draws it
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
LABELS = """(() => [...document.querySelectorAll('.label-sessions, .label-files, .label-artifacts, .label-need, .label-edit')]
  .map((e) => { const c = getComputedStyle(e); return {cls: e.className.replace(' tight', ''), tight: e.classList.contains('tight'),
    text: e.textContent, transform: c.textTransform,
    spacing: c.letterSpacing, weight: c.fontWeight, colour: c.color, fill: c.backgroundColor, size: c.fontSize,
    svg: e.querySelectorAll('svg').length}; }))()"""                     # every head's label as drawn
HEAD = """(() => { const h = document.querySelector('#sessions .section-head'), l = h.querySelector('.label-sessions');
  const n = h.querySelector('.label-need');
  return {bar: Math.round(document.getElementById('bar').getBoundingClientRect().width), text: l.innerText,
    whole: l.scrollWidth <= l.clientWidth, number: n.innerText.trim(), numberWhole: n.scrollWidth <= n.clientWidth}; })()"""


async def three_looks(person, _app) -> dict:
    """Quiet, coloured, then quiet at zoom 150."""
    page, seen = person.page, {}                                             # the page; per look
    await page.viewport(1440, 900)                                           # the drawn window's size
    await attach_guide(page)                                                 # the guide: its Files and Artifacts
    await person.key("q", CTRL)                                              # the manager
    await until(page, "!document.getElementById('bar').hidden && !document.getElementById('files').hidden && "
                      "!document.getElementById('artifacts').hidden", 10.0)  # the three heads drawn
    await settle(0.6)
    seen["roles"] = {n: await page.eval(f"{ROLE}({n!r})") for n in ("text", "ground", "purple", "blue", "dim")}
    seen["quiet"] = await page.eval(LABELS)                                  # L1
    await person.shot("heads-caps-01-quiet")
    assert (await command(page, "widths", {"bar": 460}))["ok"]               # room for every part of the head
    await until(page, "Math.round(document.getElementById('bar').getBoundingClientRect().width) === 460", 5.0)
    assert (await command(page, "colours", {"value": "coloured"}))["ok"]     # the coloured labels
    await until(page, "document.documentElement.dataset.colours === 'coloured'"); await settle(0.6)
    seen["coloured"] = await page.eval(LABELS)                               # L2
    await person.shot("heads-caps-02-coloured")
    assert (await command(page, "colours", {"value": "quiet"}))["ok"]        # quiet again
    await page.viewport(1920, 1080)                                          # room for the head at 150 %
    assert (await command(page, "zoom", {"percent": 150}))["ok"]             # one factor
    await until(page, "window.__ade.state().settings.values.zoom === 150"); await settle(0.8)
    seen["zoom"] = await page.eval(LABELS)                                   # L3
    return seen                                                              # for the assertions


def test_the_heads_are_in_tracked_capitals(tmp_path, request):
    """L1–L3: every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("whole",), three_looks)              # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    roles = seen["roles"]                                                    # as drawn
    heads = {"label label-sessions": "Sessions", "label label-files": "Files", "label label-artifacts": "Artifacts"}
    quiet = {e["cls"]: e for e in seen["quiet"]}                             # by class
    for cls, word in heads.items():                                          # L1
        e = quiet[cls]                                                       # as drawn
        # Catches: a head in the old words' case, another tracking, or the words in the page changed to capitals.
        assert (e["text"], e["transform"], e["spacing"], e["weight"], e["colour"], e["svg"], e["tight"]) == (
            word, "uppercase", "1.82px", "700", roles["text"], 0, False), cls
    # Catches: the capitals given to every label (the orange «n need you» and the edit tag are not heads).
    assert quiet["label label-need"]["transform"] == "none" and quiet["label label-edit"]["transform"] == "none"
    coloured = {e["cls"]: e for e in seen["coloured"]}                       # L2
    for cls, weight, fill in (("label label-sessions", "700", roles["purple"]), ("label label-files", "400", roles["blue"]),
                              ("label label-artifacts", "400", roles["dim"])):
        e = coloured[cls]                                                    # as drawn
        # Catches: the coloured labels left in the old case, or forced to the text's colour (they keep the ground's ink).
        assert (e["transform"], e["spacing"], e["weight"], e["colour"], e["fill"], e["tight"]) == (
            "uppercase", "1.82px", weight, roles["ground"], fill, False), cls
    zoomed = {e["cls"]: e for e in seen["zoom"]}                             # L3
    # Catches: a tracking written in pixels (it would not follow the zoom).
    assert all(zoomed[cls]["spacing"] == "2.73px" and not zoomed[cls]["tight"] for cls in heads), seen["zoom"]


async def narrow(person, _app) -> dict:
    """The bar at 240 px, twelve need you."""
    page = person.page                                                       # the page
    await unfolded(person)                                                   # the manager
    await until(page, "window.__ade.state().need_you === 12 && !!window.__ade.state().waited", 10.0)
    assert (await command(page, "widths", {"bar": 240}))["ok"]               # the narrowest the drag allows
    await until(page, "Math.round(document.getElementById('bar').getBoundingClientRect().width) === 240", 5.0)
    await settle(0.8)                                                        # the head fitted
    await person.shot("heads-caps-03-narrowest")
    return await page.eval(HEAD)                                             # as drawn


def test_the_capitals_never_cut_the_label_at_the_narrowest_bar(tmp_path, request):
    """L4: every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("head_need",), narrow)               # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: the tracking's extra width cutting «SESSIONS» (an ellipsis) where giving the tracking away would fit it.
    assert seen == {"bar": 240, "text": "SESSIONS", "whole": True, "number": "12", "numberWhole": True}
