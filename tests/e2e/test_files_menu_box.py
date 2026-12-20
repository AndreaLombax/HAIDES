"""The Files rows' menu as a box (where it stands, what closes it, where the focus goes back, the row's band), in
headless Chrome at 1440×900 on the fake app with the scenes `files`, `files_sub` and `files_menu`. Placed at the
pointer and moved left and up to stay whole inside the window; in a peek of the left bar, whole inside the bar, so the
peek stays while the pointer is on it. Closed by Esc, by a press elsewhere (swallowed whole), by a right press on
another row (which opens that row's), by the window's blur and resize, by a change of the zoom, by another session
selected, by a wheel turn over the Files list; a push of the same session keeps it open and the row's band on the
rebuilt row. The focus goes back where it was. The branch's right press and the checkout list keep their own ways.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_files_menu_box.py [--shots DIR]
"""
import asyncio                                                               # pauses
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.clip_page import right_press                                  # a right press at a point
from tests.e2e.files_menu_page import (BANDED, BOX, FILE, FOCUS, MENU, at, choose, entry_at, esc, hover, move, press,
                                       ready, row, run, unfold)              # the shared means
from tests.e2e.look_a_page import ACCENT                                     # every element the accent paints
from tests.e2e.pane_page import command                                      # a command, as a click sends it
from tests.e2e.peek_page import settled                                      # a peek's slide ended
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
EDGE = """(p => { const e = document.querySelector(p); e.scrollIntoView({block: 'center'});
  e.dispatchEvent(new MouseEvent('contextmenu', {bubbles: true, cancelable: true, button: 2,
    clientX: innerWidth - 3, clientY: innerHeight - 3})); return 1; })"""   # a right press's event at the corner
BAND = """(p => { const probe = document.createElement('i'); probe.style.background = 'var(--row-hover)';
  document.getElementById('bar').append(probe); const want = getComputedStyle(probe).backgroundColor; probe.remove();
  return {row: getComputedStyle(document.querySelector(p)).backgroundColor, band: want}; })"""  # the row and the band
BAR = "(r => ({left: r.left, right: r.right, top: r.top, bottom: r.bottom}))(document.getElementById('bar').getBoundingClientRect())"
PEEKED = "document.getElementById('bar').classList.contains('peek')"         # the bar shown by its peek


async def placing(person) -> dict:
    """A right press near the window's lower right corner: the box moved left and up, whole inside the window."""
    page = person.page                                                       # page 1
    await page.eval(f"{EDGE}({json.dumps(row('Makefile'))})")                # the row's menu, asked at the corner
    seen = {"box": await until(page, BOX, 5)}                                # where it stands
    await esc(person)                                                        # closed
    seen["plain"] = await press(person, "README.md")                         # a real press: the box at the pointer
    seen["at"], seen["box_plain"] = await at(person, "README.md"), await page.eval(BOX)  # the press; the box
    await esc(person)                                                        # closed
    return seen


async def band(person) -> dict:
    """The row keeps its band while its menu is open and the pointer is elsewhere; no accent of the menu's own."""
    page, seen = person.page, {}                                             # the page; what was found
    await press(person, "README.md")                                         # open
    await move(person, 900, 450)                                             # the pointer in the centre
    seen["open"] = await page.eval(f"{BAND}({json.dumps(row('README.md'))})")  # banded by the class
    seen["accent"] = [n for n in await page.eval(ACCENT) if "popup" in n or "menu-open" in n]  # none named
    await person.shot("files-menu-02-band")
    await esc(person)                                                        # closed
    seen["closed"] = await page.eval(f"{BAND}({json.dumps(row('README.md'))})")  # no band without the class
    return seen


async def closes(person) -> dict:
    """Each close path once; the menu after it (None: closed), and what the press did besides."""
    page, seen = person.page, {}                                             # the page; what was found
    await page.eval("(window.__ade.focus(), 1)")                             # the keys to the terminal
    await press(person, "README.md")                                         # open
    seen["focus_open"] = await page.eval(FOCUS)                              # the menu has the keys
    await esc(person)                                                        # Esc
    seen["focus_back"] = await page.eval(FOCUS)                              # back to the terminal
    await press(person, "README.md")                                         # open
    x, y = await at(person, "Makefile", 8)                                   # a file row elsewhere, left of the box
    await (await person.front()).mouse(x, y)                                 # a left press there
    seen["elsewhere"] = {"menu": await page.eval(MENU), "file": await page.eval(FILE)}  # swallowed: nothing opened
    await press(person, "README.md")                                         # open
    seen["other_row"] = {"menu": await press(person, "billing", 8), "band": await page.eval(BANDED)}  # that row's
    await esc(person)                                                        # closed
    for name, how in (("blur", "(window.dispatchEvent(new Event('blur')), 1)"), ("wheel", None),
                      ("zoom", None), ("resize", None)):                     # the window's own closes
        await press(person, "README.md")                                     # open
        if how:                                                              # an event of the window
            await page.eval(how)                                             # sent
        elif name == "wheel":                                                # a turn over the list
            x, y = await at(person, "Makefile", 8)                           # on the list, left of the box
            await page.wheel(x, y, 60)                                       # turned
        elif name == "zoom":                                                 # a push with another zoom
            await command(page, "zoom", {"percent": 110})                    # pushed
        else:                                                                # another size
            await page.viewport(1400, 900)                                   # resized
        await asyncio.sleep(0.4)                                             # the close ran
        seen[name] = await page.eval(MENU)                                   # closed
    await command(page, "zoom", {"percent": 100})                            # back
    await page.viewport(1440, 900)                                           # back
    return seen


async def pushes(person) -> dict:
    """A push of the same session keeps the menu and the band on the rebuilt row; another session closes it."""
    page, seen = person.page, {}                                             # the page; what was found
    await press(person, "README.md")                                         # open
    before = await page.eval(f"(window.__old = document.querySelector({json.dumps(row('README.md'))}), 1)")
    await command(page, "open-file", {"path": "Makefile"})                   # a push that redraws the rows
    await until(page, f"{FILE} === 'Makefile'", 5)                           # pushed
    seen["kept"] = {"menu": await page.eval(MENU), "band": await page.eval(BANDED), "rebuilt": await page.eval(
        f"window.__old !== document.querySelector({json.dumps(row('README.md'))})"), "before": before}
    await command(page, "select", {"session": "00000003"})                   # another session, by a push
    await until(page, "window.__ade.state().view.selected === '00000003'", 5)
    await asyncio.sleep(0.3)                                                 # the push drawn
    seen["session"] = {"menu": await page.eval(MENU), "band": await page.eval(BANDED)}
    await command(page, "select", {"session": "00000002"})                   # back
    await until(page, f"!!document.querySelector({json.dumps(row('README.md'))})", 15)
    await command(page, "close-file")                                        # no file shown
    return seen


async def head(person) -> dict:
    """The branch's right press shows or hides its name, no menu; with the checkout list open, a right press on a row
    only closes the list."""
    page, seen = person.page, {}                                             # the page; what was found
    shown = "window.__ade.state().view.branch_shown"                         # the branch's name shown
    seen["before"] = await page.eval(shown)                                  # as it was
    r = await page.eval("(r => [r.left + r.width / 2, r.top + r.height / 2])(document.querySelector('#files "
                        ".branch-icon').getBoundingClientRect())")           # the branch's icon
    await right_press(person, r[0], r[1])                                    # the name hidden
    seen["after"] = await until(page, f"{shown} !== {json.dumps(seen['before'])} && 'toggled'", 5)
    seen["menu"] = await page.eval(MENU)                                     # no menu of ours
    r = await page.eval("(r => [r.left + r.width / 2, r.top + r.height / 2])(document.querySelector('#files "
                        ".branch-icon').getBoundingClientRect())")           # moved by the name hidden
    await (await person.front()).mouse(r[0], r[1])                           # a left press: the list
    seen["list"] = await until(page, "(e => !!e && !e.hidden)(document.querySelector('#files .wt-list'))", 5)
    seen["first"] = await press(person, "README.md")                         # closes the list only
    seen["list_after"] = await page.eval("(e => !!e && !e.hidden)(document.querySelector('#files .wt-list'))")
    seen["second"] = await press(person, "README.md")                        # now the menu
    await esc(person)                                                        # closed
    await command(page, "toggle-branch")                                     # the name back
    return seen


async def peeked(person) -> dict:
    """The bar hidden, then peeked at the left edge: a right press near its right edge places the box inside the bar;
    the pointer on the last entry 600 ms keeps the peek; the entry still acts."""
    page, seen = person.page, {}                                             # the page; what was found
    await command(page, "edge-peek", {"value": "on"})                        # the setting
    await command(page, "wing", {"wing": "bar", "shown": False})             # the bar hidden
    await until(page, "document.getElementById('bar').hidden", 5)
    await move(person, 720, 450)                                             # in the centre, then
    await move(person, 0, 450)                                               # at the left edge, resting
    await until(page, PEEKED, 5)                                             # peeked
    await settled(page, "left")                                              # slid in
    bar = await page.eval(BAR)                                               # its box
    _x, y = await at(person, "README.md")                                    # the row in view
    right = await page.eval(f"document.querySelector({json.dumps(row('README.md'))}).getBoundingClientRect().right")
    x = min(right, bar["right"]) - 16                                        # near the bar's right edge, on the row
    await move(person, x, y)                                                 # inside the peek all the way
    await right_press(person, x, y)                                          # the menu
    seen["bar"], seen["box"] = bar, await until(page, BOX, 5)                # both boxes
    ex, ey = await entry_at(person, "Copy relative path")                    # the last entry
    await move(person, ex, ey)                                               # the pointer on it
    await asyncio.sleep(0.6)                                                 # twice the peek's leave time
    seen["held"] = await page.eval(PEEKED)                                   # still peeked
    await person.shot("files-menu-03-peek")
    await page.eval("(window.__writes.length = 0, 1)")                       # counted from here
    await choose(person, "Copy relative path")                               # acts
    seen["writes"] = await until(page, "window.__writes.length && window.__writes.slice()", 5)
    await command(page, "wing", {"wing": "bar", "shown": True})              # back
    return seen


async def checks(person, app) -> dict:
    """Every value read once, then judged."""
    await ready(person)                                                      # row 00000002, its tree
    await unfold(person, "billing")                                          # one level more
    await hover(person, "README.md")                                         # a resting pointer
    return {"placing": await placing(person), "band": await band(person), "closes": await closes(person),
            "pushes": await pushes(person), "head": await head(person), "peek": await peeked(person)}


def test_the_box_its_closes_and_its_band(tmp_path, request):
    """Every value read once, then judged."""
    seen = run(tmp_path, request, checks)                                    # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    p, b, c, u, h, k = (seen[n] for n in ("placing", "band", "closes", "pushes", "head", "peek"))
    # Catches: a box cut by the window's right or lower edge, or a margin lost.
    box = p["box"]                                                           # asked at the corner
    assert box["right"] <= box["w"] - 5 and box["bottom"] <= box["h"] - 5 and box["left"] > 0 and box["top"] > 0, box
    # Catches: a box not at the pointer when it fits.
    assert abs(p["box_plain"]["left"] - p["at"][0]) <= 1 and abs(p["box_plain"]["top"] - p["at"][1]) <= 1, p
    # Catches: the row losing its band while its menu is open, a band without the menu, an accent of the menu's.
    assert b["open"]["row"] == b["open"]["band"] and b["closed"]["row"] != b["open"]["band"] and b["accent"] == [], b
    # Catches: the focus kept by the menu or lost; a press elsewhere that also acts; another row's press not reopening.
    assert (c["focus_open"], c["focus_back"]) == ("menu", "term"), c
    assert c["elsewhere"] == {"menu": None, "file": None}, c
    assert c["other_row"]["menu"][0] == "Show in the file manager" and c["other_row"]["band"] == ["billing"], c
    assert [c[n] for n in ("blur", "wheel", "zoom", "resize")] == [None] * 4, c
    # Catches: a push closing the menu or losing the band of the rebuilt row; another session leaving it open.
    assert u["kept"]["menu"] and u["kept"]["band"] == ["README.md"] and u["kept"]["rebuilt"], u
    assert u["session"] == {"menu": None, "band": []}, u
    # Catches: the branch's right press opening a menu; the checkout list's first right press opening one too.
    assert h["after"] == "toggled" and h["menu"] is None and h["list"] is True, h
    assert h["first"] is None and h["list_after"] is False and h["second"], h
    # Catches: a box leaving the peeked bar (the peek then closes under the menu), or its entry no longer acting.
    bar, pbox = k["bar"], k["box"]                                           # the two boxes
    assert pbox["left"] >= bar["left"] and pbox["right"] <= bar["right"] and pbox["bottom"] <= bar["bottom"], k
    assert k["held"] is True and k["writes"] == ["README.md"], k
