"""The key menu hidden in one press, and shown again from its peek: a small arrow at the menu's right end, after
«settings», drawn as the list's `‹` is. Its glyph follows the person's setting `key_menu`, not the peek: `⌄` «Hide the
key menu» while the setting is `shown`, a press sends `setting key_menu hidden`; `⌃` «Keep the key menu shown» while
it is `hidden` (the menu then seen only in the lower edge's peek), a press sends `setting key_menu shown`. In the
session alone's peek the setting is `shown`, so the arrow reads `⌄`. A press keeps the focus where it is. In headless
Chrome on the fake app with the scene `whole` at 1440×900, the guide's row attached; no session is started.

The arrow was typed with the font's glyphs `⌄` and `⌃`, which sit at the font's own heights in their box; it is now a
drawn chevron, centred, so a check reads which way the drawing points (`down` for `⌄`, `up` for `⌃`) where it read the
glyph.
The rest at the lower edge is made at x 300, off its middle: the middle holds the hidden menu's grip, which
shows the menu as soon as the pointer is over it, so a rest there would no longer prove that the edge itself
brings the menu back.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_menu_arrow.py [--shots DIR]
"""
import asyncio                                                               # the browser and the app's process
import json                                                                  # every value, printed
from pathlib import Path                                                     # a person's folder for the pictures

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import CTRL                                               # modifier bits
from tests.e2e.peek_page import attach_guide, focus, gone, move, peeked, settled, window  # the edge peek's parts
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
ARROW = """(() => { const a = document.querySelector('#keymenu .menu-arrow'); if (!a) return null;
  const r = a.getBoundingClientRect(), s = document.querySelector('#keymenu .menu-settings').getBoundingClientRect();
  const p = a.querySelector('svg.icon path'), length = p ? p.getTotalLength() : 0;
  const text = !p ? a.textContent : p.getPointAtLength(length / 2).y > p.getPointAtLength(0).y ? 'down' : 'up';
  return {text, title: a.title, label: a.getAttribute('aria-label'), x: r.left, w: r.width,
    h: r.height, cx: r.left + r.width / 2, cy: r.top + r.height / 2, drawn: a.getClientRects().length > 0,
    settings_end: s.right, cells: [...a.parentElement.children].map((e) => [...e.classList]
      .filter((k) => k !== 'ctl').join(' '))}; })()"""                      # the arrow as drawn, beside «settings»
MENU = """(() => { const k = document.getElementById('keymenu'); return {hidden: k.hidden,
  peek: k.classList.contains('peek'), setting: window.__ade.state().settings.values.key_menu}; })()"""
VIEW = "JSON.stringify(window.__ade.state().view)"                          # the shared view, as pushed
HIDDEN = "window.__ade.state().settings.values.key_menu === 'hidden' && document.getElementById('keymenu').hidden"
SHOWN = "window.__ade.state().settings.values.key_menu === 'shown' && !document.getElementById('keymenu').hidden"


def pictures(person, request) -> None:
    """The look's pictures go to `--shots DIR` when it is given, else to the test's own folder."""
    shots = request.config.getoption("--shots")                              # a person's folder, or none
    if shots:                                                                # given
        person.dir = Path(shots).resolve()                                   # there
        person.dir.mkdir(parents=True, exist_ok=True)                        # made when missing


async def rest_at_the_bottom(page) -> dict:
    """From the middle, rest at the lower edge until the menu is peeked and in place: the arrow then."""
    await move(page, 720, 450); await move(page, 300, 899)                   # a rest at the lower edge, off the grip
    assert await peeked(page, "bottom"); await settled(page, "bottom")       # shown whole, its slide ended
    return await page.eval(ARROW)                                            # as drawn in the peek


async def the_arrow(person) -> dict:
    """The session alone's peek; the manager's menu; a press of `⌄`; the peek with the setting hidden; a press of `⌃`."""
    page, seen = person.page, {}                                             # page 1; what was found
    seen["alone_peek"] = await rest_at_the_bottom(page)                      # the session alone: the setting shown
    await move(page, 720, 450); assert await gone(page, "bottom")            # out of it: gone
    await person.key("q", CTRL)                                              # the manager, the focus in the list
    await until(page, "!document.getElementById('bar').hidden && !document.getElementById('keymenu').hidden")
    await asyncio.sleep(0.4)                                                 # drawn
    seen["shown"] = await page.eval(ARROW)                                   # at the menu's right end
    assert seen["shown"] is not None, "no arrow at the key menu's right end"  # nothing to press
    await person.shot("menu-arrow-01-right-end")
    seen["view"], seen["focus"] = await page.eval(VIEW), await focus(page)  # before the press
    await (await person.front()).mouse(seen["shown"]["cx"], seen["shown"]["cy"])  # `⌄` pressed and released
    seen["hid"] = [await until(page, HIDDEN), await page.eval(MENU), await page.eval(VIEW), await focus(page)]
    seen["peeked"] = await rest_at_the_bottom(page)                          # hidden by the setting: the peek
    await person.shot("menu-arrow-02-peeked-hidden")
    await (await person.front()).mouse(seen["peeked"]["cx"], seen["peeked"]["cy"])  # `⌃` pressed and released
    seen["back"] = [await until(page, SHOWN), await until(page, f"(m => !m.peek && m)({MENU})"), await focus(page)]
    seen["after"] = await page.eval(ARROW)                                   # shown again, `⌄`
    return seen                                                              # for the assertions


def test_the_arrow_hides_the_menu_and_its_peek_shows_it_again(tmp_path, request):
    """`⌄` at the right end hides the menu by the setting; in the peek `⌃` shows it again; the session alone reads `⌄`."""
    async def body():
        async with window(tmp_path) as person:                               # every wing hidden
            pictures(person, request)                                        # where the look's pictures go
            await attach_guide(person.page)                                  # the guide's terminal: the session alone
            return await the_arrow(person)                                   # the checks
    seen = asyncio.run(body())                                               # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    shown, peek, alone = seen["shown"], seen["peeked"], seen["alone_peek"]   # the arrow's three moments
    # Catches: no arrow, one before «settings», one drawn otherwise than the list's (a 24 px box), or not at the end.
    assert shown is not None and shown["cells"] == ["menu-shell", "menu-settings", "menu-arrow"]
    assert (shown["text"], shown["title"], shown["label"], shown["drawn"]) == ("down", "Hide the key menu",
                                                                              "Hide the key menu", True)
    assert (shown["w"], shown["h"], shown["x"] + shown["w"]) == (24, 24, 1416)  # at the right end
    assert shown["settings_end"] == shown["x"] - 18                          # «settings» 18 px before it
    # Catches: a press that writes the view (the wing `menu`, which a fold empties) instead of the setting, or one
    # that takes the focus.
    assert seen["hid"][0] is True and seen["hid"][2] == seen["view"] and seen["hid"][3] == seen["focus"]
    # Catches: a glyph that follows the peek instead of the setting (`⌃` in the session alone's peek, whose press
    # would change nothing), or `⌄` where the setting hid the menu.
    assert (alone["text"], alone["title"]) == ("down", "Hide the key menu")
    assert (peek["text"], peek["title"], peek["label"]) == ("up", "Keep the key menu shown", "Keep the key menu shown")
    # Catches: `⌃` that does not bring the menu back for real (the peek left over a shown menu), or takes the focus.
    assert seen["back"][0] is True and seen["back"][1]["peek"] is False and seen["back"][2] == seen["focus"]
    assert (seen["after"]["text"], seen["after"]["title"]) == ("down", "Hide the key menu")
