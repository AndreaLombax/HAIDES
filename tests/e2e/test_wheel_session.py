"""The wheel inside a session, on the fake app in headless Chrome at 1440×900. No
session is started: the pty runs `cat -v`, so what reaches it comes back as text.

- scene `mouse` (the attach's stand-in asks for the mouse first): with no key and no press in the page, one wheel turn
  over the terminal reaches the pty as a mouse report; a wheel turn over the bar's list before it reaches nothing of
  the terminal and reports no input; the page that turned the wheel owns the terminal afterwards (a paste, which is
  no press, then reaches the pty), as after a press;
- the default stand-in (no mouse asked): a wheel turn with no press sends nothing:
  xterm would turn it into ↑ and ↓ keys for the prompt.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_wheel_session.py [--shots DIR]
"""
import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
ROW = "00000002"                                                             # a running row of the default fixture
COMMAND = ("fetch('command', {{method: 'POST', headers: {{'Content-Type': 'application/json'}}, "
           "body: JSON.stringify({{name: {!r}, args: {}}})}}).then((r) => r.json())")  # sent with no key, no press
RECORD = """(() => { window.__sent = []; const send = WebSocket.prototype.send;
  WebSocket.prototype.send = function (d) {
    window.__sent.push(typeof d === 'string' ? d : 'bytes:' + (d.byteLength === undefined ? d.length : d.byteLength));
    return send.call(this, d); };
  return true; })()"""                                                       # every frame the page sends, in order
ATTACHED = ("(t => t.kind === 'attach' && t.alive && t.session === '00000002' && !t.card)"
            "(window.__ade.state().terminal)")                               # the row's stand-in runs, drawn
MOUSE_ASKED = "document.querySelector('#term .xterm').classList.contains('enable-mouse-events')"  # the widget's mode
BEFORE_FIRST_INPUT = """(() => { const at = window.__sent.findIndex((f) => f.includes('"type": "input"') || f.includes('"type":"input"'));
  const before = at < 0 ? window.__sent : window.__sent.slice(0, at);
  return {first: at < 0 ? null : window.__sent[at], bytes: before.filter((f) => f.startsWith('bytes:')).length}; })()"""
PASTE = ("(text => { const t = document.querySelector('#term textarea'); const d = new DataTransfer(); "
         "d.setData('text/plain', text); t.dispatchEvent(new ClipboardEvent('paste', "
         "{clipboardData: d, bubbles: true, cancelable: true})); return true; })")  # no key, no pointer press


async def middle(page, selector: str) -> "tuple[float, float]":
    """The middle of the first element matching `selector`, as drawn."""
    box = await until(page, f"(e => e && e.offsetWidth > 0 && (r => [r.left + r.width / 2, r.top + r.height / 2])"
                            f"(e.getBoundingClientRect()))(document.querySelector({selector!r}))")  # laid out
    return box[0], box[1]                                                    # x, y


async def attached(person) -> None:
    """The bar shown and the row selected and attached, by commands only: no key, no pointer press."""
    page = person.page                                                       # page 1
    await page.viewport(1440, 900)                                           # the drawn window's size
    await page.eval(COMMAND.format("wing", "{wing: 'bar', shown: true}"))    # the list in sight
    await page.eval(COMMAND.format("select", f"{{session: {ROW!r}, open: true}}"))  # the explicit open
    await until(page, ATTACHED, 20)                                          # attached and drawn
    await person.front()                                                     # its frames are written


async def mouse_checks(person, app) -> dict:
    """Scene `mouse`: a turn over the list, then one over the terminal; then a paste, which is no press."""
    page, seen = person.page, {}                                             # page 1; what was found
    await attached(person)                                                   # no press anywhere
    await until(page, MOUSE_ASKED, 20)                                       # the stand-in asked for the mouse
    await page.eval(RECORD)                                                  # what the page sends from now on
    x, y = await middle(page, "#sessions")                                   # the bar's list
    await page.wheel(x, y, -120)                                             # a turn over the list
    x, y = await person.cell_xy(10, 5)                                       # inside the terminal
    await page.wheel(x, y, -120)                                             # a turn over the terminal, up
    seen["reported"] = await person.wait_screen(lambda s: "^[[<64;" in s)    # the report, as the pty received it
    seen["order"] = await page.eval(BEFORE_FIRST_INPUT)                      # what the turns sent first
    await person.shot("wheel-reached-the-pty")
    await page.eval(f"{PASTE}('owned')")                                   # dropped unless this page owns it
    seen["pasted"] = await person.wait_screen(lambda s: "owned" in s)        # the backend took it: the owner
    return seen                                                              # for the assertions


def test_a_wheel_turn_over_the_terminal_reaches_a_program_that_asked_for_the_mouse(tmp_path, request):
    """With no key and no press in the page, the first turn over the terminal reaches the pty as one SGR mouse
    report; the turn over the list before it sent nothing and reported nothing; the page owns the terminal after."""
    seen = run_pair(tmp_path, request, ("mouse",), mouse_checks)             # the scene's checks
    # catches the defect of the probe of 2026-11-27: the page dropped the widget's report until it had pressed
    assert seen["reported"] is not None, "the wheel turn never reached the pty"
    # catches a turn over the list reported as input, or sending bytes to the terminal
    assert seen["order"] == {"first": '{"type":"input","value":true}', "bytes": 0}, seen["order"]
    # catches a wheel that reached the pty without making its page the owner (a paste would then be dropped)
    assert seen["pasted"] is not None, "the page that turned the wheel does not own the terminal"


async def plain_checks(person, app) -> dict:
    """The default stand-in (no mouse asked): a turn over the terminal, then a key typed there as the barrier."""
    page, seen = person.page, {}                                             # page 1; what was found
    await attached(person)                                                   # no press anywhere
    seen["mouse"] = await page.eval(MOUSE_ASKED)                             # never asked by this stand-in
    await page.eval(RECORD)                                                  # what the page sends from now on
    x, y = await person.cell_xy(10, 5)                                       # inside the terminal
    await page.wheel(x, y, -120)                                             # a turn up: ↑ for a prompt, if sent
    await page.wheel(x, y, 120)                                              # a turn down: ↓
    await page.eval("window.__ade.focus() || true")                          # the keys go to the terminal
    await person.type("b")                                                 # a press: reported, then its byte
    seen["screen"] = await person.wait_screen(lambda s: "b" in s)            # everything before it has arrived
    seen["order"] = await page.eval(BEFORE_FIRST_INPUT)                      # what came before the key's report
    return seen                                                              # for the assertions


def test_with_no_mouse_asked_a_wheel_turn_sends_nothing(tmp_path, request):
    """No mouse asked: the turns are not reported and send no key; the key typed after them arrives alone."""
    seen = run_pair(tmp_path, request, (), plain_checks)                     # the default fake app
    assert seen["mouse"] is False                                            # the stand-in asked for nothing
    # catches a wheel reported as input with no mouse asked: xterm's ↑ ↓ would then reach a prompt
    assert seen["order"] == {"first": '{"type":"input","value":true}', "bytes": 0}, seen["order"]
    # catches ↑ or ↓ written to the pty by a stray turn
    assert seen["screen"] is not None and "^[" not in seen["screen"], seen["screen"]
