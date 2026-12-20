"""A visible way back for the key menu hidden by the setting (the person: «i can hide the shell/settings bottom panel
but never recover it. Find a way to make take it back without impacting it on the UI.»). In headless Chrome on the
fake app with the scene `whole` at 1440×900, the guide's row attached, in the manager; no session is started.

1. With the setting `key_menu` shown there is no grip. Hidden: one small grip is drawn centred at the window's bottom
   edge, in the margin the menu left (it takes no row: the pane still ends 12 px above the window's bottom), dim, its
   title «Show the key menu».
2. The pointer over it peeks the menu at once (no rest at the edge); the grip, lit, stays over the peek's bottom
   margin; the pointer away closes the peek.
3. With «Edge peek» off the grip still peeks the menu (it is the menu's own way back), and the peek stays through a
   push while the pointer rests on it (the edge peek closes on the setting turned off, not at every push).
4. A press on it shows the menu for good (`key_menu` reads `shown`) and the grip is gone.
5. A press held while the pointer crosses the grip (a selection, a drag) peeks nothing, as at the edge.
6. While a panel is open there is no grip (the panel's Esc brings the window back); in the session alone neither (the
   fold brings the manager back).

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_menu_grip.py [--shots DIR]
"""
import asyncio                                                               # the browser and the app's process
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import CTRL                                               # modifier bits
from tests.e2e.pane_page import command                                      # a command from the page
from tests.e2e.peek_page import attach_guide, move, window                  # the guide attached; the pointer
from tests.e2e.test_menu_arrow import pictures                               # where the pictures go
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
GRIP = """(() => { const g = document.querySelector('.menu-grip');
  if (!g || g.hidden || !g.getClientRects().length) return null;
  const r = g.getBoundingClientRect(), b = getComputedStyle(g, '::before');
  return {title: g.title, label: g.getAttribute('aria-label'), cx: r.left + r.width / 2, cy: r.top + r.height / 2,
    bottom: r.bottom, w: r.width, h: r.height, bar: [b.width, b.height], colour: b.backgroundColor,
    top: document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2) === g}; })()"""  # the grip as drawn
PANE = "(r => [r.top, r.bottom])(document.getElementById('pane').getBoundingClientRect())"  # the centre's box
PEEKED = "document.getElementById('keymenu').classList.contains('peek')"  # the menu shown as a peek
ROLE = ("((name) => { const d = document.createElement('div'); d.style.color = `var(--${name})`; "
        "document.body.append(d); const c = getComputedStyle(d).color; d.remove(); return c; })")  # a role as drawn
SETTING = "window.__ade.state().settings.values"                             # the person's settings, as pushed


async def hover_peeks(page, grip: dict) -> bool:
    """Move onto the grip from the middle: whether the menu peeks within a second (no rest at the edge needed)."""
    await move(page, 720, 450); await asyncio.sleep(0.2)                     # away from every edge
    await move(page, grip["cx"], grip["cy"])                                 # onto the grip
    try:
        await until(page, PEEKED, 1.0)                                       # peeked
    except AssertionError:                                                   # not within the second
        return False
    return True


async def held_button(page, grip: dict) -> bool:
    """A press in the middle, held while the pointer moves onto the grip (a selection or a drag crossing it), then
    released there: whether the menu peeked meanwhile (it must not, as the edge refuses a held button)."""
    await move(page, 720, 450); await asyncio.sleep(0.2)                     # away from every edge
    down = {"x": 720, "y": 450, "button": "left", "buttons": 1, "clickCount": 1}  # the main button
    await page.send("Input.dispatchMouseEvent", {"type": "mousePressed", **down})  # pressed in the terminal
    await move(page, 720, 700, buttons=1); await move(page, grip["cx"], grip["cy"], buttons=1)  # dragged onto it
    await asyncio.sleep(0.8)                                                 # longer than a rest
    peeked = await page.eval(PEEKED)                                         # shown, or not
    await page.send("Input.dispatchMouseEvent", {"type": "mouseReleased", **down, "x": grip["cx"], "y": grip["cy"],
                                                 "buttons": 0})              # released over the grip
    await asyncio.sleep(0.3)                                                 # settled
    return peeked                                                            # for the assertions


async def with_peek_off(person, page, seen: dict) -> None:
    """«Edge peek» off: the grip still peeks, and the peek stays through a push while the pointer rests on it;
    then a press shows the menu for good."""
    assert (await command(page, "edge-peek", {"value": "off"}))["ok"]        # the edge peek off
    await until(page, f"{SETTING}.edge_peek === 'off'"); await asyncio.sleep(0.3)
    seen["peeks_off"] = await hover_peeks(page, seen["grip"])                # still the menu's way back
    await asyncio.sleep(0.4)                                                 # its slide ended
    assert (await command(page, "widths", {"bar": 300}))["ok"]               # a push, the pointer resting on the grip
    await until(page, "window.__ade.state().view.widths.bar === 300"); await asyncio.sleep(0.5)  # pushed, drawn
    seen["after_push"] = await page.eval(PEEKED)                             # still peeked
    await (await person.front()).mouse(seen["grip"]["cx"], seen["grip"]["cy"])  # pressed and released
    seen["pressed"] = bool(await until(page, f"{SETTING}.key_menu === 'shown' && "
                                             "!document.getElementById('keymenu').hidden", 5.0))
    await asyncio.sleep(0.4)                                                 # drawn
    seen["after"] = await page.eval(GRIP)                                    # the menu shown: no grip


async def over_a_panel(person, page) -> list:
    """The menu hidden again and the help panel opened: [the grip then, the grip once Esc closed the panel]."""
    assert (await command(page, "setting", {"name": "key_menu", "value": "hidden"}))["ok"]  # hidden again
    await until(page, f"{SETTING}.key_menu === 'hidden'"); await asyncio.sleep(0.3)
    await page.eval("(document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'help'})), 1)")  # as `?` opens it
    await until(page, "!document.getElementById('panel').hidden"); await asyncio.sleep(0.4)
    open_ = await page.eval(GRIP)                                            # none over the panel
    await person.key("Escape")                                               # closed
    await until(page, "document.getElementById('panel').hidden"); await asyncio.sleep(0.4)
    return [open_, await page.eval(GRIP)]                                    # back once it closed


async def checks(person) -> dict:
    """The grip absent, then drawn; a held button; hovered; the edge peek off; pressed; a panel; the session alone."""
    page, seen = person.page, {}                                             # the page; per case
    await attach_guide(page)                                                 # the guide's terminal
    await person.key("q", CTRL)                                              # the manager
    await until(page, "!document.getElementById('bar').hidden && !document.getElementById('keymenu').hidden")
    await asyncio.sleep(0.4)                                                 # drawn
    seen["shown"] = await page.eval(GRIP)                                    # the menu shown: no grip
    assert (await command(page, "setting", {"name": "key_menu", "value": "hidden"}))["ok"]  # the person hides it
    await until(page, f"{SETTING}.key_menu === 'hidden' && document.getElementById('keymenu').hidden")
    await asyncio.sleep(0.4)                                                 # drawn
    seen["pane"] = await page.eval(PANE)                                     # the centre with the menu hidden
    seen["grip"] = await page.eval(GRIP)                                     # the grip, at rest
    seen["roles"] = {name: await page.eval(f"{ROLE}({name!r})") for name in ("dim", "accent")}  # its two colours
    await person.shot("menu-grip-01-bottom-edge")
    if seen["grip"]:                                                         # there is one to use
        seen["held"] = await held_button(page, seen["grip"])                 # a drag crossing it
        seen["peeks"] = await hover_peeks(page, seen["grip"])                # the pointer over it
        await asyncio.sleep(0.4)                                             # its slide ended
        seen["lit"] = await page.eval(GRIP)                                  # over the peek, lit
        await person.shot("menu-grip-02-hovered-peek")
        await move(page, 720, 450)                                           # away
        seen["gone"] = bool(await until(page, f"!{PEEKED}", 3.0))            # the peek closed
        await with_peek_off(person, page, seen)                              # off; a push; the press
    seen["panel"] = await over_a_panel(person, page)                         # none over a panel
    assert (await command(page, "fold"))["ok"]                               # the session alone
    await until(page, "document.getElementById('app').hasAttribute('data-alone')"); await asyncio.sleep(0.4)
    seen["alone"] = await page.eval(GRIP)                                    # no grip there
    return seen


def test_a_grip_brings_back_the_hidden_key_menu(tmp_path, request):
    """Every value read once, then judged."""
    async def body():
        async with window(tmp_path) as person:                               # every wing hidden
            pictures(person, request)                                        # where the pictures go
            return await checks(person)                                      # the checks
    seen = asyncio.run(body())                                               # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: a grip drawn while the menu is shown.
    assert seen["shown"] is None
    # Catches: no way back drawn while the setting hides the menu, one off centre, one that takes a row of the centre,
    # or one not dim at rest.
    g = seen["grip"]                                                         # at rest
    assert g is not None and (g["title"], g["label"]) == ("Show the key menu", "Show the key menu")
    assert abs(g["cx"] - 720) <= 0.5 and g["bottom"] == 900 and g["bar"] == ["32px", "3px"] and g["top"] is True
    assert seen["pane"][1] == 884 and g["colour"] == seen["roles"]["dim"]   # the margin kept; dim
    # Catches: a grip the pointer must rest on (or that needs the edge peek), one hidden under the peek it opened, or
    # a peek that stays after the pointer left.
    assert seen["peeks"] is True and seen["lit"] is not None and seen["lit"]["top"] is True
    assert seen["lit"]["colour"] == seen["roles"]["accent"] and seen["gone"] is True
    assert seen["peeks_off"] is True                                         # the edge peek off: still peeks
    # Catches: the grip's peek closed by the next push while «Edge peek» is off (closed at every push, not at the turn).
    assert seen["after_push"] is True
    # Catches: a drag or a selection crossing the bottom middle that slides the menu in over the content.
    assert seen["held"] is False
    # Catches: a grip drawn over an open panel, where it could not peek; or one not back once the panel closed.
    assert seen["panel"][0] is None and seen["panel"][1] is not None
    # Catches: a press that leaves the menu hidden, or a grip left over the menu shown.
    assert seen["pressed"] is True and seen["after"] is None
    # Catches: a grip in the session alone.
    assert seen["alone"] is None
