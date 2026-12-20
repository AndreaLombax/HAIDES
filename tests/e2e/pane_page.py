"""What the pane's browser checks share: the rows of the scene `pane`, the
pane's facts as the page draws them, a command sent from the page as a click sends it, a pointer pressed and
released apart, and every command the page sends, recorded."""
from __future__ import annotations

import asyncio                                                               # pauses
import json                                                                  # values written into page scripts

from tests.e2e.native_page import IN_ROOM, SESSIONS, bring                   # the session list, scrolled by the browser
from tests.e2e.test_window import click_row, until                           # a row's click; a page condition
from tests.fakes.scenes.pane import (ASLEEP, ATTACHED, ENDS, FAIL_LAUNCH, FLIPPER, GONE, INTERACTIVE_SID,  # the rows
                                     NEEDS, NO_LAUNCH, PLAIN)                # and the two launch folders

INTERACTIVE = f"sid:{INTERACTIVE_SID}"                                       # the interactive row's key (`model.session`)
__all__ = ["ASLEEP", "ATTACHED", "ENDS", "FAIL_LAUNCH", "FLIPPER", "GONE", "INTERACTIVE", "NEEDS", "NO_LAUNCH", "PLAIN"]
FACTS = """(() => { const t = window.__ade.state().terminal; const term = document.getElementById('term');
  const card = document.querySelector('.pane-card'); const note = document.querySelector('.term-note');
  const shown = (e) => !!e && !e.hidden && getComputedStyle(e).display !== 'none';
  return {card: t.card && t.card.kind, words: t.card && [t.card.title, ...t.card.lines].join('\\n'), kind: t.kind,
          session: t.session, note: t.note, term: (e => getComputedStyle(e).visibility === 'hidden' ? 'none' : getComputedStyle(e).display)(term),
          blank: window.__ade.screen().trim() === '', drawn: shown(card) ? card.innerText.trim() : null,
          note_shown: shown(note) ? note.textContent : null}; })()"""          # what the pane shows, as drawn
COMMAND = ("fetch('command', {{method: 'POST', headers: {{'Content-Type': 'application/json'}}, "
           "body: JSON.stringify({{name: {}, args: {}}})}}).then((r) => r.json())")  # what a click would send
SENT = """(() => { if (!window.__sent) { window.__sent = []; const f = window.fetch;
  window.fetch = (url, opts) => { try { const b = JSON.parse((opts && opts.body) || 'null'); if (b && b.name)
  window.__sent.push(b.name); } catch (e) {} return f(url, opts); }; } return 1; })()"""  # every command sent
SCREEN_FULL = "window.__ade.screen().includes('made-up line 80 of the attached screen')"  # the attached row's screen


async def command(page, name: str, args: "dict | None" = None) -> dict:
    """One command from the page, as a click sends it; its answer."""
    return await page.eval(COMMAND.format(json.dumps(name), json.dumps(args or {})))  # the table's answer


async def facts(page) -> dict:
    """The pane as pushed and as drawn: the card's kind and words, the pty, the note, the widget shown or not."""
    return await page.eval(FACTS)                                            # plain values


ARM = """(kind => { window.__caught = new Promise((done) => { const end = performance.now() + 10000;
  const tick = () => { const t = window.__ade.state().terminal; const card = document.querySelector('.pane-card');
    const held = t.card && t.card.kind === kind && card && !card.hidden
      && (e => getComputedStyle(e).visibility === 'hidden' ? 'none' : getComputedStyle(e).display)(document.getElementById('term')) === 'none' && window.__ade.screen().trim() === '';
    if (held) return done(%s);
    if (performance.now() > end) return done(null);
    requestAnimationFrame(tick); };
  tick(); }); return 1; })""" % FACTS                                          # watched at every frame, in the page


async def arm_card(page, kind: str) -> None:
    """Start watching, frame by frame, for the first frame that draws a card of `kind` over a cleared, hidden widget
    (a card the next poll may replace within a second is caught all the same)."""
    await page.eval(f"{ARM}({json.dumps(kind)})")                            # the watch runs in the page


async def caught_card(page) -> dict:
    """The pane's facts at the first frame the armed watch saw its card (None after ten seconds without one)."""
    return await page.eval("window.__caught")                                # awaited in the page


async def until_card(page, kind: str) -> dict:
    """Wait until the pane draws a card of `kind`, the widget hidden and its screen blank; the facts at that frame."""
    await arm_card(page, kind)                                               # watched from now
    return await caught_card(page)                                           # as drawn then


IN_VIEW = f"(key => {IN_ROOM}({json.dumps(SESSIONS)}, key))"                # a row against the session list's room


async def show_row(page, key: str) -> None:
    """Turn the session list by the browser's own wheel until the row `key` is wholly in the rows' room (the list's
    box less the hint's line while it is shown); an assertion error when it never comes into view (a synthetic
    `WheelEvent` scrolls nothing natively)."""
    await bring(page, SESSIONS, key)                                         # in view, or a failure


async def click_listed(person, key: str) -> None:
    """A real click on the row `key`, the list turned by the browser's wheel first until the row is wholly in view."""
    await show_row(person.page, key)                                         # in view
    await click_row(person, key)                                             # pointer pressed and released


async def attach_full(person) -> None:
    """The attached row clicked, until its full screen and its prompt are drawn."""
    await click_listed(person, ATTACHED)                                     # a click on its row
    await until(person.page, SCREEN_FULL, 15.0)                              # its screen, a prompt at its end


async def press(page, x: float, y: float) -> None:
    """The main button pressed at (x, y), not released."""
    await page.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y})  # there
    await page.send("Input.dispatchMouseEvent", {"type": "mousePressed", "x": x, "y": y, "button": "left",
                                                 "clickCount": 1})           # down


async def release(page, x: float, y: float) -> None:
    """The main button released at (x, y)."""
    await page.send("Input.dispatchMouseEvent", {"type": "mouseReleased", "x": x, "y": y, "button": "left",
                                                 "clickCount": 1})           # up


async def row_centre(page, key: str) -> "list[float]":
    """The middle of the row `key` in the session list."""
    return await page.eval(f"(() => {{ const r = document.querySelector('#sessions .row[data-key={json.dumps(key)}]')"
                           ".getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()")


async def settle(seconds: float = 0.3) -> None:
    """A pause for a push to be drawn."""
    await asyncio.sleep(seconds)                                             # the page draws
