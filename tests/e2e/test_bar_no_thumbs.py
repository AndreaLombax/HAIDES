"""No thumb over the left bar's lists (the person: «the scroll bar on the left side (files session artifacts) needs to
go»), in headless Chrome on the fake app with the scene `crowd`: the Files tree of 501 lines and the help panel open at
1440×900, then Sessions at 1440×560. No session is started.

N1. Files and Sessions both overflow; hovered, turned by the wheel, the pointer resting over them: no thumb is shown and
    the thumbs' layer holds none whose region lies in the bar; the help panel's thumb shows when it is hovered.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_bar_no_thumbs.py [--shots DIR]
"""
import asyncio                                                               # a rest
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e import bars_scenes                                            # each region brought to scroll
from tests.e2e.bars_page import PAGE, point, thumb, turn, until_thumb        # read and turned
from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome

pytestmark = pytest.mark.browser                                             # collected only with --e2e
IN_BAR = """(() => { const layer = document.querySelector('body > .scroll-bars'), bar = document.getElementById('bar');
  const kids = layer ? [...layer.children] : [], inBar = kids.filter((t) => t.scroller && bar.contains(t.scroller));
  return {bar: inBar.length, shown: inBar.filter((t) => Number(getComputedStyle(t).opacity) > 0).length}; })()"""
OVER = "(e => e.scrollHeight > e.clientHeight + 40)(document.querySelector({!r}))"  # a list longer than its room


async def bar_list(page, region: str) -> dict:
    """One list of the bar: it overflows; hovered, a wheel turn, the pointer resting: its thumb and the layer's."""
    seen = {"over": await page.eval(OVER.format(PAGE[region]))}              # longer than its room
    await point(page, region, "centre"); await asyncio.sleep(0.3)            # hovered
    seen["hovered"] = [(await thumb(page, region))["shown"], await page.eval(IN_BAR)]
    await turn(page, region, 100)                                            # a wheel turn over it
    seen["turned"] = [(await thumb(page, region))["shown"], await page.eval(IN_BAR)]
    await point(page, region, "edge"); await asyncio.sleep(0.6)              # the pointer resting on its right edge
    seen["resting"] = [(await thumb(page, region))["shown"], await page.eval(IN_BAR)]
    return seen                                                              # for the judging


async def checks(person, _app) -> dict:
    """Files with the help panel open; the panel's own thumb; then Sessions in a short window."""
    page, seen = person.page, {}                                             # the page; per region
    await bars_scenes.crowd(person)                                          # Files 501 lines, the help panel open
    seen["files"] = await bar_list(page, "files")                            # no thumb
    await person.shot("bar-no-thumbs-01-files")
    await point(page, "panel", "centre")                                     # the help panel hovered
    seen["panel"] = await until_thumb(page, "panel", "shown", 1.5)           # its thumb shows
    await bars_scenes.short(person)                                          # Sessions at 1440×560
    seen["sessions"] = await bar_list(page, "sessions")                      # no thumb
    await person.shot("bar-no-thumbs-02-sessions")
    return seen                                                              # for the assertions


def test_the_left_bars_lists_show_no_thumb(tmp_path, request):
    """N1: every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("crowd",), checks)                   # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    none = [False, {"bar": 0, "shown": 0}]                                   # no thumb, none in the layer for the bar
    for region in ("files", "sessions"):                                     # the two that overflow here
        s = seen[region]                                                     # as read
        # Catches: a list that does not overflow (the check would prove nothing), or a thumb drawn over the bar.
        assert s["over"] is True and s["hovered"] == none and s["turned"] == none and s["resting"] == none, region
    # Catches: the thumbs taken from every region instead of the bar's lists alone.
    assert seen["panel"] is not None
