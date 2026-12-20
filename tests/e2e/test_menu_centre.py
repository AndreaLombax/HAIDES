"""H5 (task p9c2e1): the key menu's keys centred on the window (the person, 9 December: «the bottom instruction (ctrl+q
session, help …) not centered»; measured on his 1920×1154 screenshot: the keys at x ≈ 1143, the pane's middle, the
window's 960), in headless Chrome on the fake app with the scene `whole`. No session is started.

With the bar open, at 1920×1154 and 1440×900: the keys' middle within ±1 px of the window's middle, or, where that
would leave less than 16 px before the right cell (its first drawn part: the shell control, settings, the chevron),
of the spot that keeps exactly 16 px (the keys moved left only as far as needed). The same with a file open beside the session (the widest
keys) and with the bar folded away.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_menu_centre.py [--shots DIR]
"""
import asyncio                                                               # pauses
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import CTRL                                               # modifier bits
from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome
from tests.e2e.pane_page import command                                      # a command as a click sends it
from tests.e2e.peek_page import attach_guide                                 # the guide attached
from tests.e2e.test_menu_clicks import TO_LIST                               # the focus to the list
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
MANAGER = "!document.getElementById('bar').hidden && !document.getElementById('app').hasAttribute('data-alone')"
KEYS = """(() => { const k = document.querySelector('#keymenu .menu-keys').getBoundingClientRect();
  const kids = [...document.querySelector('#keymenu .menu-right').children].filter((e) => e.getClientRects().length);
  const cell = Math.min(...kids.map((e) => e.getBoundingClientRect().left)), r2 = (v) => Math.round(v * 100) / 100;
  return {window: innerWidth / 2, keys: r2(k.left + k.width / 2), width: r2(k.width), right: r2(k.right),
    cell: r2(cell)}; })()"""                                                 # the keys; the right cell's first part


async def cases(person, _app) -> dict:
    """The manager at both sizes; a file open; the bar folded."""
    page, seen = person.page, {}                                             # the page; per case
    await page.viewport(1920, 1154)                                          # the person's window
    await attach_guide(page)                                                 # the guide selected
    await person.key("q", CTRL); await until(page, MANAGER, 5.0)             # the manager
    await page.eval(TO_LIST); await asyncio.sleep(0.6)                       # the list's keys
    seen["1920"] = await page.eval(KEYS)                                     # bar open
    await person.shot("menu-centre-1920")
    await page.viewport(1440, 900); await asyncio.sleep(0.8)
    seen["1440"] = await page.eval(KEYS)                                     # bar open
    assert (await command(page, "open-file", {"path": "guide/build.py"}))["ok"]  # a file beside the session
    await until(page, "!document.getElementById('filepane').hidden", 5.0)
    await page.eval(TO_LIST); await asyncio.sleep(0.8)                       # the widest keys
    seen["file"] = await page.eval(KEYS)                                     # a file open
    await person.shot("menu-centre-file-1440")
    assert (await command(page, "close-file", {}))["ok"]                     # the file closed
    await command(page, "wing", {"wing": "bar", "shown": False})             # the bar folded away
    await until(page, "document.getElementById('bar').hidden", 5.0); await asyncio.sleep(0.6)
    seen["folded"] = await page.eval(KEYS)                                   # no bar
    return seen                                                              # for the assertions


def centred(c: dict) -> bool:
    """On the window's middle (±1), or moved left only as far as 16 px before the right cell needs (±1)."""
    on_middle = abs(c["keys"] - c["window"]) <= 1                            # the rule
    moved = c["keys"] < c["window"] and abs(c["cell"] - c["right"] - 16) <= 1  # kept clear of the right cell
    return on_middle or moved                                                # either


def test_the_keys_stand_on_the_windows_middle(tmp_path, request):
    """H5: every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("whole",), cases)                    # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    for name in ("1920", "1440", "file", "folded"):                          # each layout
        c = seen[name]                                                       # as drawn
        # Catches: the keys on the pane's middle (the person's 1143 vs 960), or pushed under the right cell.
        assert centred(c) and c["cell"] - c["right"] >= 15, (name, c)
