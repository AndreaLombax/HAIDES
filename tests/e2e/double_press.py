"""A real double press, as a person's mouse makes one: through the page's own protocol
(`Input.dispatchMouseEvent`), one move, then a press and a release with `clickCount` 1, then a press and a release with
`clickCount` 2, at the same point. Chrome turns that into two `click`s and one `dblclick`; two presses of `clickCount`
1 give no `dblclick` (probed at the task's T0 in headless Chrome on the fake app). The harness's own `mouse` always
sends `clickCount` 1 (`tests/e2e/cdp.py`), so two of its clicks are two clicks, never a double press.

A `dispatchEvent(new MouseEvent("dblclick"))` is never used: it would skip the two real presses (and the two `select`s
they send in the list's edit mode), so a check built on it could not fail for the right reason.
"""
from __future__ import annotations

import asyncio                                                               # the hover's pause
import json                                                                  # a selector written into a page script

BOX = """(s => { const e = document.querySelector(s); if (!e) return null; const r = e.getBoundingClientRect();
  return [r.left + r.width / 2, r.top + r.height / 2]; })(%s)"""             # the middle of an element, as drawn


async def double_press(person, x: float, y: float) -> None:
    """Move to (x, y), then press and release twice there, the second press carrying `clickCount` 2."""
    page = await person.front()                                              # the page in front: drawn frames
    await page.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y})  # the pointer there
    await asyncio.sleep(0.15)                                                # a hover, as the harness's click has
    for count in (1, 2):                                                     # the first press, then the second
        for kind in ("mousePressed", "mouseReleased"):                       # down, then up
            await page.send("Input.dispatchMouseEvent", {"type": kind, "x": x, "y": y, "button": "left",
                                                         "clickCount": count})  # as the browser would send it


async def double_press_on(person, selector: str) -> list:
    """A real double press in the middle of the first element matching `selector`; the point pressed."""
    point = await person.page.eval(BOX % json.dumps(selector))               # where it is drawn
    assert point is not None, f"nothing matches {selector}"                  # a check that misses says so
    await double_press(person, point[0], point[1])                           # pressed twice
    return point                                                             # for the record
