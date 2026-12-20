"""A terminal's own links (OSC 8) follow the app's rule, in headless Chrome at 1440×900 on the fake app with the scene
`osc_links` (every pty prints a link that shows its address and one behind a word, then echoes with `cat -v`): «a
terminal's own link opens on Shift+click only; a plain click does nothing and asks nothing». In the session's terminal
and in the shell's drawer: a plain click on either link asks nothing (the page's `confirm` is replaced by a recorder
that must stay empty) and the one behind a word sends nothing; a Shift+click sends exactly ONE `open-link`, with the
address shown (as a Shift+click on a plain address sends today) or with the link's address behind the word. Both
widgets hold the one handler of `js/link_open`. Measured once and written to the evidence, never judged: whether a
Shift+click still opens the word's link while the session asked for mouse reports. No window is opened (the fake
browser keeps the address); no session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_osc_links.py [--shots DIR]
"""
import asyncio                                                               # pauses
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import SHIFT                                              # the protocol's modifier bit
from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome
from tests.e2e.shell_page import SHELL_SCREEN, attached, toggled             # a row attached; the drawer
from tests.e2e.test_edit_mode import SENT, TAKE                              # every command and its arguments
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.osc_links import HIDDEN, SHOWN, WORD                 # the two links, made up

pytestmark = pytest.mark.browser                                             # collected only with --e2e
ROW = "00000002"                                                             # a running row of the default fixture
SESSION = "window.__ade.screen()"                                            # the session's visible rows
ASKED = """(() => { if (!window.__asked) { window.__asked = []; window.__opened = [];
  window.confirm = (m) => (window.__asked.push(String(m)), false); window.open = (...a) => (window.__opened.push(a), null); }
  return 1; })()"""                                                          # the library's question and opener, recorded
QUESTIONS = "[window.__asked.splice(0), window.__opened.splice(0).length]"  # asked and opened since the last read
HELD = """import('./js/link_open.js').then((m) => window.__ade.widget().options.linkHandler === m.linkHandler,
  () => false)"""                                                            # the session's widget holds the one handler
WHERE = """((screen, t) => { const rows = screen.split('\\n'); for (let y = 0; y < rows.length; y++) {
  const x = rows[y].indexOf(t); if (x >= 0) return [x, y]; } return null; })"""  # a text's first cell on a screen
GRID = """(sel => { const r = document.querySelector(sel).getBoundingClientRect(), c = window.__ade.cell();
  return {x: r.left, y: r.top, w: c.w, h: c.h}; })"""                       # a widget's origin, the shared cell


async def click_on(person, screen: str, grid_of: str, text: str, modifiers: int = 0) -> list:
    """Press and release on the middle of `text` where `screen` shows it; the commands sent and the questions asked."""
    page = person.page                                                       # page 1
    col, row = await until(page, f"{WHERE}({screen}, {json.dumps(text)})", 10.0)  # where it stands
    grid = await page.eval(f"{GRID}({json.dumps(grid_of)})")                 # the widget's cells
    x, y = grid["x"] + (col + len(text) / 2) * grid["w"], grid["y"] + (row + 0.5) * grid["h"]  # its middle
    await page.eval(TAKE)                                                    # counted from this click
    await (await person.front()).mouse(x, y, modifiers)                      # moved, pressed and released
    await asyncio.sleep(1.0)                                                 # anything it would send or ask
    sent = [a for a in await page.eval(TAKE) if a[0] in ("open-link", "reveal-link")]  # what opens
    return [sent, *await page.eval(QUESTIONS)]                               # sent; asked; opened by the page


async def each_link(person, screen: str, grid_of: str) -> dict:
    """On one widget: a plain click on each link, then a Shift+click on each."""
    return {"plain word": await click_on(person, screen, grid_of, WORD),
            "plain shown": await click_on(person, screen, grid_of, SHOWN),
            "shift word": await click_on(person, screen, grid_of, WORD, SHIFT),
            "shift shown": await click_on(person, screen, grid_of, SHOWN, SHIFT)}


async def checks(person, _app) -> dict:
    """The session's terminal, the mouse asked once (measured), then the shell's drawer."""
    page, seen = person.page, {}                                             # page 1; what was found
    await attached(person, ROW)                                              # the session, its terminal live
    await until(page, f"{SESSION}.includes({json.dumps(WORD)})", 15)         # the links drawn
    await page.eval(SENT)                                                    # every command and its arguments
    await page.eval(ASKED)                                                   # the library's question, recorded
    seen["held"] = await page.eval(HELD)                                     # the one handler
    seen["session"] = await each_link(person, SESSION, "#term .xterm-screen")  # the session's widget
    await person.shot("osc-01-session")
    await page.eval("(window.__ade.widget().write('\\x1b[?1000h'), 1)")      # the session asks for the mouse
    seen["mouse asked"] = await click_on(person, SESSION, "#term .xterm-screen", WORD, SHIFT)  # measured only
    await page.eval("(window.__ade.widget().write('\\x1b[?1000l'), 1)")      # and no longer
    await toggled(person, True)                                              # the drawer, a shell running
    await until(page, f"{SHELL_SCREEN}.includes({json.dumps(WORD)})", 15)    # its links drawn
    seen["shell"] = await each_link(person, SHELL_SCREEN, "#shell-term .xterm-screen")  # the shell's widget
    await person.shot("osc-02-shell")
    return seen


def test_a_terminal_s_own_link_opens_on_shift_click_only(tmp_path, request):
    """Both widgets: a plain click asks nothing; Shift+click sends one `open-link`."""
    seen = run_pair(tmp_path, request, ("osc_links",), checks)               # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    evidence = request.config.getoption("--shots")                           # a person's folder, if given
    if evidence:                                                             # the measure, written down there
        with open(f"{evidence}/osc-mouse-asked.json", "w", encoding="utf-8") as out:
            json.dump(seen["mouse asked"], out)                              # never judged here
    assert seen["held"] is True                                              # the session's widget holds it
    for widget in ("session", "shell"):                                      # both terminals
        s = seen[widget]                                                     # its four clicks
        # Catches: the library's own question (`confirm`) and its window, on any click of a terminal's link.
        assert all(s[click][1:] == [[], 0] for click in s), (widget, s)
        # Catches: a plain click on a terminal's own link that opens it.
        assert s["plain word"][0] == [], (widget, s)
        # Catches: a Shift+click that opens nothing, or opens twice (the screen's text and the link's own address).
        assert s["shift word"][0] == [["open-link", {"text": HIDDEN}]], (widget, s)
        assert s["shift shown"][0] == [["open-link", {"text": SHOWN}]], (widget, s)
