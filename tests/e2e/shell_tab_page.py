"""What the Shell tab's browser checks share: the tab row as drawn, a real click on an element, where the focus is, the
Shell tab's screen (`window.__ade.shellTabScreen`) and whether its shell runs. The shell's stand-in is the fake
composition's `cat -v` in raw mode: what is typed comes back as text.
"""
from __future__ import annotations

import json                                                                  # values written into page scripts

from tests.e2e.test_window import until                                      # a page condition

TABS = "[...document.querySelectorAll('#tab-row .tab')].map((e) => e.innerText.trim())"  # the tab row's words
SHOWN = "(e => e && e.innerText.trim())(document.querySelector('#tab-row .tab.shown'))"  # the lit tab's words
SHELL_TAB = "#tab-row .tab-shell"                                            # the «Shell» tab
TAB_SCREEN = "window.__ade.shellTabScreen()"                                 # the tab's visible rows
DRAWER_SCREEN = "window.__ade.shellScreen()"                                 # the drawer's first place's rows
TAB_RUNNING = "(p => !!(p && p.running))(window.__ade.state().shell_tab)"    # a shell for the selected row
TAB_WORDS = "(e => !e.hidden && e.innerText)(document.querySelector('#shell-tab .tab-words'))"  # its words, drawn
IN_TAB = "!!(document.activeElement && document.activeElement.closest('#shell-tab'))"  # the keys go to the tab
IN_TAB_SHELL = "!!(document.activeElement && document.activeElement.closest('#shell-tab .shell-box'))"  # its widget
IN_LIST = "!!(document.activeElement && document.activeElement.closest('#bar'))"  # the keys go to the list
TO_LIST = "(document.dispatchEvent(new CustomEvent('ade:focus', {detail: 'list'})), true)"  # as a module asks it
VIEW_TAB = "window.__ade.state().view.tab"                                   # the tab as pushed
SENT_ARGS = """(() => { if (!window.__sentArgs) { window.__sentArgs = []; const f = window.fetch;
  window.fetch = (url, opts) => { try { const b = JSON.parse((opts && opts.body) || 'null'); if (b && b.name)
  window.__sentArgs.push([b.name, b.args]); } catch (e) {} return f(url, opts); }; } return 1; })()"""  # each command


def has(screen: str, text: str) -> str:
    """A script: the screen `screen` holds `text`, and returns it."""
    return f"(s => s.includes({json.dumps(text)}) && s)({screen})"           # truthy when seen


async def click(person, selector: str) -> None:
    """A real press and release in the middle of the element `selector`, once it is drawn."""
    box = await until(person.page, f"(e => e && !e.hidden && (r => r.width > 0 && [r.left + r.width / 2, r.top + "
                                   f"r.height / 2])(e.getBoundingClientRect()))(document.querySelector({selector!r}))")
    await (await person.front()).mouse(box[0], box[1])                       # pointer pressed and released


async def box_of(page, selector: str) -> list:
    """An element's box as drawn, rounded: left, top, width, height."""
    return await page.eval(f"(r => [r.left, r.top, r.width, r.height].map(Math.round))"
                           f"(document.querySelector({selector!r}).getBoundingClientRect())")
