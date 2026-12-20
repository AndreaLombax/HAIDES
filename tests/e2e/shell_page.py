"""What the shell's browser checks share: a command sent as a script (no key, no press), a row
attached, the drawer toggled as the chord and the control do it (`js/shell.toggle`), where the focus is, and the
drawer's screen (`window.__ade.shellScreen`). The shell's stand-in is the fake composition's `cat -v` in raw mode.
"""
from __future__ import annotations

import json                                                                  # values written into page scripts

from tests.e2e.cdp import CTRL                                               # modifier bits
from tests.e2e.test_window import click_row, until                           # a row's click; a page condition

COMMAND = ("fetch('command', {{method: 'POST', headers: {{'Content-Type': 'application/json'}}, "
           "body: JSON.stringify({{name: {!r}, args: {}}})}}).then((r) => r.json())")  # as a click would send it
TOGGLE = "import('./js/shell.js').then((m) => (m.toggle(), true))"          # the chord's and the control's function
SHELL_SCREEN = "window.__ade.shellScreen()"                                  # the drawer's visible rows
IN_SHELL = "!!(document.activeElement && document.activeElement.closest('#shell'))"  # the keys go to the shell
IN_TERM = "!!(document.activeElement && document.activeElement.closest('#term'))"    # the keys go to the session
DRAWN = "(e => !e.hidden && e.offsetHeight > 0)(document.getElementById('shell'))"  # the drawer laid out
RUNNING = "window.__ade.state().shell.running"                               # a shell for the selected row
PASTE = ("(text => { const t = document.querySelector('#shell textarea'); const d = new DataTransfer(); "
         "d.setData('text/plain', text); t.dispatchEvent(new ClipboardEvent('paste', "
         "{clipboardData: d, bubbles: true, cancelable: true})); return true; })")  # the browser's paste event


async def attached(person, row: str) -> None:
    """The manager at 1440×900, the row clicked (attached, the focus in its terminal)."""
    page = person.page                                                       # page 1
    await page.viewport(1440, 900)                                           # the drawn window's size
    await person.key("q", CTRL)                                              # the reserved chord: the manager
    await until(page, "!document.getElementById('bar').hidden")              # unfolded
    await click_row(person, row)                                             # selected, attached
    await until(page, f"(t => t.kind === 'attach' && t.alive && t.session === {row!r} && !t.card)"
                      "(window.__ade.state().terminal)", 20)                 # live
    await until(page, IN_TERM)                                               # the focus in it


async def toggled(person, shown: bool) -> None:
    """`js/shell.toggle` (what the chord and the control run); the drawer then drawn or not, the focus moved."""
    await person.page.eval(TOGGLE)                                           # the `shell` command, then the focus
    if shown:                                                                # opened
        await until(person.page, f"{DRAWN} && {RUNNING}", 15)                # drawn, a shell running
        await until(person.page, IN_SHELL)                                   # the focus in it
    else:                                                                    # closed
        await until(person.page, f"!({DRAWN})")                              # not drawn
        await until(person.page, IN_TERM)                                    # the focus back in the session


async def typed(person, text: str) -> None:
    """Printable text key by key, as a person types it; `/` with its own physical key (the harness names none)."""
    page = await person.front()                                              # in front
    for character in text:                                                   # each character
        if character != "/":                                                 # a letter or a digit
            await person.type(character)                                     # the harness's key
            continue                                                         # the next one
        for kind in ("keyDown", "keyUp"):                                    # `/`: Slash, 191, its text
            await page.send("Input.dispatchKeyEvent", {"type": kind, "key": "/", "code": "Slash",
                                                       "windowsVirtualKeyCode": 191, "nativeVirtualKeyCode": 191,
                                                       **({"text": "/", "unmodifiedText": "/"} if kind == "keyDown" else {})})


def has(text: str) -> str:
    """A script: the drawer's screen holds `text`, and returns it."""
    return f"(s => s.includes({json.dumps(text)}) && s)({SHELL_SCREEN})"     # truthy when seen


async def drawer_box(page) -> dict:
    """The middle of the drawer's widget and its height, as drawn."""
    return await until(page, "(e => e && e.offsetHeight > 0 && (r => ({x: r.left + r.width / 2, y: r.top + r.height / 2,"
                             " h: r.height}))(e.getBoundingClientRect()))(document.getElementById('shell-term'))")
