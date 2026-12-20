"""The subagent view, in headless
Chrome on the fake app at 1440×900:

- scene `crowd`: an interactive row (its card «Open in another terminal») with a subagent shown: the card is not
  displayed and the items start at the pane's top margin; with `main` the card is back;
- scene `agent_view`: the items are a text column scrolled by the browser's own wheel (`Input.dispatchMouseEvent`, as
  `person.wheel` sends it; a synthetic `WheelEvent` scrolls nothing natively): a wheel of 120 px over an item of 120
  lines moves the column by 120 px, the item's last line is reached and nothing scrolls past the end; a re-read with
  nothing new keeps every element; scrolled up, an added item does not move the view; at the end, the view follows.

No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_agent_view.py [--shots DIR]
"""
import asyncio                                                               # pauses
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command as a click sends it; a pause
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes import crowd                                         # the interactive row with subagents
from tests.fakes.scenes.agent_view import GROWS, LONG, NUDGE, TALKS          # the long item; the one that grows

pytestmark = pytest.mark.browser                                             # collected only with --e2e
LEDGER = f"sid:{crowd.LEDGER_SID}"                                           # interactive, 31 subagents
WHEEL_PX = 120                                                               # one notch of a mouse wheel
GEOMETRY = """(() => { const tab = document.getElementById('session-tab').getBoundingClientRect();
  const card = document.querySelector('.pane-card'), items = document.querySelector('.agent-view .items');
  return {card: [getComputedStyle(card).display, card.getBoundingClientRect().height],
          items: items.offsetParent ? items.getBoundingClientRect().top - tab.top : null}; })()"""  # the card; the items
COLUMN = """(() => { const b = document.querySelector('.agent-view .items'), r = b.getBoundingClientRect();
  const items = [...b.querySelectorAll('.item')].filter((e) => !e.hidden && e.getClientRects().length);
  const first = items.find((e) => e.getBoundingClientRect().bottom > r.top + 0.5);
  const all = [...b.querySelectorAll('.item')], last = all[all.length - 1].getBoundingClientRect();
  const long = all[1] && all[1].getBoundingClientRect();
  return {count: all.length, top: b.scrollTop, end: b.scrollHeight - b.clientHeight, x: r.left + r.width / 2,
          y: r.top + r.height / 2, anchor: first ? [all.indexOf(first), first.getBoundingClientRect().top] : null,
          last_in_view: !all[all.length - 1].hidden && last.bottom <= r.bottom + 1,
          long: long ? [long.top, long.bottom, r.bottom] : null}; })()"""      # the column as drawn
MARK = "(() => { document.querySelectorAll('.agent-view .item').forEach((e) => { e.__kept = 1; }); return 1; })()"
KEPT = "(() => { const i = [...document.querySelectorAll('.agent-view .item')]; return [i.filter((e) => e.__kept).length, i.length]; })()"


async def card_checks(person, _app) -> dict:
    """`ledger` selected (its card), its first subagent shown, then `main` again."""
    page, seen = person.page, {}                                             # the page; what was found
    await unfolded(person)                                                   # the manager, at 1440×900
    await command(page, "select", {"session": LEDGER})                       # an interactive row: its card
    await until(page, "(t => t.card && t.card.kind === 'elsewhere')(window.__ade.state().terminal) && "
                      "window.__ade.state().panels.strip.length", 30.0)      # the card and the strip
    agent = await page.eval("window.__ade.state().panels.strip[0].agent")    # its first subagent
    await command(page, "show-subagent", {"agent": agent})                   # shown
    await until(page, "document.querySelectorAll('.agent-view .item').length", 15.0)
    await settle(0.5)                                                        # drawn
    seen["shown"] = await page.eval(GEOMETRY)                                # the card and the items
    await person.shot("agent-view-01-interactive-row")
    await command(page, "show-subagent", {})                                 # `main`
    await until(page, "window.__ade.state().view.subagent === null", 5.0)
    await settle(0.5)                                                        # drawn
    seen["main"] = await page.eval(GEOMETRY)                                 # the card back
    return seen                                                              # for the assertions


def test_a_subagent_shown_on_an_interactive_row_takes_the_whole_pane(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("crowd",), card_checks)              # the interactive row with subagents
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: the card «Open in another terminal» left above the subagent's items (it took half the pane).
    assert seen["shown"] == {"card": ["none", 0], "items": 16}               # the items at the pane's 16 px margin
    # Catches: the card gone for good once a subagent was shown.
    assert seen["main"]["card"][0] == "flex" and seen["main"]["card"][1] > 0 and seen["main"]["items"] is None


async def wheel(page, column: dict, dy: float, times: int = 1) -> dict:
    """The browser's own wheel over the column's middle, `times` notches of `dy`; the column once it settled."""
    for _ in range(times):                                                   # one notch at a time
        await page.wheel(column["x"], column["y"], dy)                       # `Input.dispatchMouseEvent`
        await asyncio.sleep(0.4)                                             # a smooth scroll ends
    await settle(0.4)                                                        # drawn
    return await page.eval(COLUMN)                                           # as it stands


async def grows(page) -> dict:
    """`NUDGE` restarted (the scene adds one item to `GROWS`); the column once the item is drawn."""
    count = (await page.eval(COLUMN))["count"]                               # before
    await command(page, "restart", {"session": NUDGE})                       # the scene's trigger
    await until(page, f"document.querySelectorAll('.agent-view .item').length > {count}", 10.0)  # re-read
    await settle(0.5)                                                        # drawn
    return await page.eval(COLUMN)                                           # as it stands


async def column_checks(person, _app) -> dict:
    """`LONG` under the wheel, its elements over a re-read; `GROWS` up and at the end while it grows."""
    page, seen = person.page, {}                                             # the page; what was found
    await unfolded(person)                                                   # the manager, at 1440×900
    await command(page, "select", {"session": TALKS})                        # the row with two subagents
    await until(page, "window.__ade.state().panels.strip.length === 2", 15.0)
    await command(page, "show-subagent", {"agent": LONG})                    # the long item
    await until(page, "document.querySelectorAll('.agent-view .item').length === 3", 15.0)
    await settle(0.8)                                                        # drawn, at the end
    seen["long_end"] = end = await page.eval(COLUMN)                         # as first drawn
    seen["long_up"] = await wheel(page, end, -WHEEL_PX)                      # one notch up
    seen["long_down"] = await wheel(page, end, WHEEL_PX, 4)                  # down, and past where it ends
    await person.shot("agent-view-02-long-item")
    await page.eval(MARK)                                                    # every element marked
    await asyncio.sleep(3.0)                                                 # more than one re-read (2 s)
    seen["kept"] = await page.eval(KEPT)                                     # still the same objects
    await command(page, "show-subagent", {"agent": GROWS})                   # the one that grows
    await until(page, "document.querySelectorAll('.agent-view .item').length >= 41", 15.0)
    await settle(0.8)                                                        # drawn, at the end
    first = await page.eval(COLUMN)                                          # at the end
    seen["grows_up"] = await wheel(page, first, -WHEEL_PX, 3)                # three notches up
    seen["added_up"] = await grows(page)                                     # an item added while up
    seen["grows_end"] = await wheel(page, first, WHEEL_PX, 6)                # back at the end
    seen["added_end"] = await grows(page)                                    # an item added at the end
    return seen                                                              # for the assertions


def test_the_items_are_a_text_column_under_the_wheel_kept_and_followed_only_at_the_end(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("agent_view",), column_checks)      # the scene's two subagents
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    end, up, down = seen["long_end"], seen["long_up"], seen["long_down"]     # the long item's three places
    assert end["top"] > 0 and abs(end["top"] - end["end"]) <= 1              # first drawn at the end
    # Catches: a wheel that moves one item a notch (the long item jumped 1,657 px and its middle could not be read).
    assert abs((end["top"] - up["top"]) - WHEEL_PX) <= 1                     # the column moved by the wheel's 120 px
    assert abs((up["long"][0] - end["long"][0]) - WHEEL_PX) <= 1             # and the long item with it
    # Catches: an item whose last line cannot be reached, or a column scrolled past its end.
    assert abs(down["top"] - down["end"]) <= 1 and down["long"][1] <= down["long"][2] + 1
    # Catches: every item rebuilt at each re-read (every two seconds) although nothing changed.
    assert seen["kept"] == [3, 3]
    # Catches: the view pulled to the end by a new item while the person reads further up.
    grown_up, added_up = seen["grows_up"], seen["added_up"]                  # before and after the item came
    assert not grown_up["last_in_view"] and added_up["count"] == grown_up["count"] + 1
    assert added_up["anchor"][0] == grown_up["anchor"][0] and abs(added_up["anchor"][1] - grown_up["anchor"][1]) <= 1
    assert not added_up["last_in_view"]                                      # still where it was
    # Catches: a view that no longer follows a growing subagent while the person is at its end.
    assert seen["grows_end"]["last_in_view"] and seen["added_end"]["last_in_view"]
    assert seen["added_end"]["count"] == seen["grows_end"]["count"] + 1
