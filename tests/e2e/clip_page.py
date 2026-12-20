"""What the clipboard's browser checks share (`test_clip_links.py`): the clipboard granted to the page's origin, the
page told it has the focus (headless Chrome has no window to focus), the writes recorded, a drag that selects, a right
press, and the browser's menu recorded with whether the page kept it. Headless Chrome keeps its own clipboard in
memory: the desktop's is never read or written.
"""
from __future__ import annotations

import json                                                                  # values written into page scripts

from tests.e2e.test_window import until                                      # a page condition

GRANTED = ["clipboardReadWrite", "clipboardSanitizedWrite"]                  # the protocol's names for read and write
WRITES = """(() => { window.__writes = []; const c = navigator.clipboard, write = c.writeText.bind(c);
  c.writeText = (text) => { window.__writes.push(text); return write(text); }; return true; })()"""  # each write, kept
MENUS = """(() => { window.__menus = []; window.addEventListener('contextmenu', (e) => window.__menus.push(
  {inside: ['#term', '#shell', '#bar'].map((r) => e.target.closest(r) && r.slice(1)).find(Boolean)
     || e.target.tagName.toLowerCase(),
   kept: e.defaultPrevented})); return true; })()"""                         # each menu asked, after the page's own
SAID = "(e => e ? e.textContent : '')(document.querySelector('#keymenu .said'))"  # the message line
WHERE = """(t => { const rows = window.__ade.screen().split('\\n'); for (let y = 0; y < rows.length; y++) {
  const x = rows[y].indexOf(t); if (x >= 0) return [x, y]; } return null; })"""  # a text's first cell on the screen


async def origin(page) -> str:
    """The page's origin, as the browser's permissions name it."""
    return await page.eval("location.origin")                                # scheme, host and port


async def clipboard_on(person) -> None:
    """The clipboard granted to the page's origin, and the page told it has the focus (no window here to focus)."""
    page = person.page                                                       # page 1
    await person.chrome.browser.send("Browser.grantPermissions", {"permissions": GRANTED,
                                                                  "origin": await origin(page)})  # read and write
    await page.send("Emulation.setFocusEmulationEnabled", {"enabled": True})  # the document counts as focused


async def refuse_read(person) -> None:
    """Reading the clipboard refused to the page's origin, as a person's «Block» at the browser's question does."""
    await person.chrome.browser.send("Browser.setPermission", {"permission": {"name": "clipboard-read"},
                                                               "setting": "denied", "origin": await origin(person.page)})


async def put(page, text: str) -> None:
    """Text written to the clipboard by the check itself (as another program would have copied it)."""
    await page.eval(f"navigator.clipboard.writeText({json.dumps(text)}).then(() => true)")  # in the clipboard


async def held(page) -> str:
    """What the clipboard holds now."""
    return await page.eval("navigator.clipboard.readText()")                 # read through the page


async def right_press(person, x: float, y: float, modifiers: int = 0) -> None:
    """A right button pressed and released at (x, y), with modifiers (Shift)."""
    page = await person.front()                                              # drawn, in front
    await page.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y, "modifiers": modifiers})
    for kind, buttons in (("mousePressed", 2), ("mouseReleased", 0)):        # the press, then its release
        await page.send("Input.dispatchMouseEvent", {"type": kind, "x": x, "y": y, "button": "right",
                                                     "buttons": buttons, "clickCount": 1, "modifiers": modifiers})


async def drag(person, start: "tuple[float, float]", end: "tuple[float, float]", steps: int = 4) -> list:
    """A left press at `start`, moved to `end` in steps with the button held, then released there; what the page had
    written to the clipboard just before the release."""
    page = await person.front()                                              # drawn, in front
    await page.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": start[0], "y": start[1]})
    await page.send("Input.dispatchMouseEvent", {"type": "mousePressed", "x": start[0], "y": start[1],
                                                 "button": "left", "buttons": 1, "clickCount": 1})  # pressed
    for i in range(1, steps + 1):                                            # dragged, the button held
        x = start[0] + (end[0] - start[0]) * i / steps                       # a step to the right
        y = start[1] + (end[1] - start[1]) * i / steps                       # and down, if asked
        await page.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y, "button": "left",
                                                     "buttons": 1})          # still held
    before = await page.eval("window.__writes.slice()")                      # nothing yet, while dragging
    await page.send("Input.dispatchMouseEvent", {"type": "mouseReleased", "x": end[0], "y": end[1],
                                                 "button": "left", "buttons": 0, "clickCount": 1})  # released
    return before                                                            # for the assertion


async def word_edges(person, text: str) -> "tuple[tuple[float, float], tuple[float, float]]":
    """Where a drag over `text` on the session's screen starts and ends: a quarter into its first cell, and a quarter
    into the cell after its last."""
    col, row = await until(person.page, f"{WHERE}({json.dumps(text)})", 10.0)  # where it stands
    grid = await person.page.eval("window.__ade.cell()")                     # origin and cell size
    y = grid["y"] + (row + 0.5) * grid["h"]                                  # the row's middle
    return (grid["x"] + (col + 0.25) * grid["w"], y), (grid["x"] + (col + len(text) + 0.25) * grid["w"], y)
