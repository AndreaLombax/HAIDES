"""The scroll bars' checks' regions, each brought into a state where it scrolls, on its scene: Sessions, Files and the
help panel (`crowd`, in a 1440×560 window), the Diff tab and the file pane (`diff_many`), a subagent's view
(`agent_view`), the drawer and the Shell tab after a paste of 20 KB, and the session's terminal (`shell`). Each setup
leaves its regions at their top, the pointer out of them.
"""
from __future__ import annotations

import asyncio                                                               # a fifth of a second between reads

from tests.e2e.bars_page import NOTCH, PAGE, pasted, place, point, turn, words  # the regions, read and turned
from tests.e2e.pair_rig import unfolded                                      # the manager unfolded
from tests.e2e.pane_page import command                                      # a page's command
from tests.e2e.shell_page import TOGGLE, attached                            # the drawer; a row attached
from tests.e2e.shell_tab_page import IN_TAB_SHELL, SHELL_TAB, TAB_RUNNING, TO_LIST, click  # the Shell tab
from tests.e2e.test_window import until                                      # a page condition

MANY = f"{0xc0 + 8:08x}"                                                     # crowd's row on 5,000 folders (501 lines)
GUIDE, LONG_FILE = "0000000d", "guide/long.py"                               # diff_many's row; its 450-line file
TALKS, LONG_AGENT = "00000051", "a0000000000000051"                          # agent_view's row; its long subagent
ONE = "00000002"                                                             # a running row of the default fixture
HELP = "(document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'help'})), true)"  # `?`'s panel, as asked


async def crowd(person) -> list:
    """`crowd` at 1440×900: the row on 5,000 folders selected (Files: 501 lines), the help panel open (longer than its
    room); the region: panel (the bar's lists show no thumb). `short` then gives Sessions its turn."""
    page = person.page                                                       # page 1
    await unfolded(person)                                                   # the manager at 1440×900
    await command(page, "select", {"session": MANY, "now": True})            # a click's command
    await until(page, f"document.querySelectorAll('{PAGE['files']} > *').length === 501", 30)  # its tree
    await page.eval(HELP)                                                    # the help panel
    await until(page, "!document.getElementById('panel').hidden && document.getElementById('panel').scrollHeight > "
                      "document.getElementById('panel').clientHeight + 40", 10)  # open, longer than its room
    await person.front()                                                     # in front: frames run
    return ["panel"]                                                         # its region


async def short(person) -> list:
    """After `crowd`: the panel closed, a 1440×560 window, where the session list scrolls; its region."""
    page = person.page                                                       # page 1
    await person.key("Escape")                                               # the panel closes
    await until(page, "document.getElementById('panel').hidden")             # closed
    await page.viewport(1440, 560)                                           # a short window
    await until(page, f"(e => e.scrollHeight > e.clientHeight + 100)(document.querySelector({PAGE['sessions']!r}))")
    await settled(page, PAGE["sessions"])                                    # the bar's sections balanced again
    return ["sessions"]                                                      # its region


async def settled(page, sel: str) -> None:
    """Until the region's room is the same over five reads a fifth of a second apart (the bar's sections are
    balanced again after a new window size, `js/bar_split`)."""
    seen = []                                                                # its heights, read
    for _ in range(50):                                                      # ten seconds at most
        seen.append(await page.eval(f"document.querySelector({sel!r}).clientHeight"))  # its room now
        if len(seen) >= 5 and len(set(seen[-5:])) == 1:                      # still
            return                                                           # settled
        await asyncio.sleep(0.2)                                             # a fifth of a second
    raise AssertionError(f"{sel}: its room never settled: {seen[-5:]}")      # a failure, not a hang


async def diff_many(person) -> list:
    """`diff_many`: the guide's Diff tab with its long file unfolded, and that file in the file pane."""
    page = person.page                                                       # page 1
    await unfolded(person, GUIDE)                                            # the manager, the row clicked
    await command(page, "tab", {"tab": "diff"})                              # its Diff tab
    await command(page, "diff-unfold", {"path": LONG_FILE, "unfolded": True})  # the long file open in it
    await until(page, "(e => e && e.scrollHeight > e.clientHeight + 400)(document.querySelector('#diff-tab "
                      ".diff-scroll'))", 20)                                 # long
    await command(page, "open-file", {"path": LONG_FILE})                    # beside it, in the file pane
    await until(page, "(e => e && e.scrollHeight > e.clientHeight + 400)(document.querySelector('#filepane "
                      ".file-body'))", 20)                                   # long
    await person.front()                                                     # in front: frames run
    return ["diff", "file"]                                                  # its regions


async def agent_view(person) -> list:
    """`agent_view`: the long subagent's view shown."""
    page = person.page                                                       # page 1
    await unfolded(person)                                                   # the manager at 1440×900
    await command(page, "select", {"session": TALKS})                        # the row with two subagents
    await until(page, "window.__ade.state().panels.strip.length === 2", 15)  # both listed
    await command(page, "show-subagent", {"agent": LONG_AGENT})              # the long one
    await until(page, "(e => e && e.scrollHeight > e.clientHeight + 400)(document.querySelector('#session-tab "
                      ".agent-view .items'))", 15)                           # long
    await person.front()                                                     # in front: frames run
    return ["agent"]                                                         # its region


async def shells(person, tab: bool = True) -> list:
    """`shell`: a row attached; the drawer's shell, a key and a paste of 20 KB in it; with `tab`, the Shell tab's
    shell the same way, the drawer shown under it."""
    page = person.page                                                       # page 1
    await attached(person, ONE)                                              # its terminal live
    regions = ["drawer"]                                                     # the drawer's at least
    if tab:                                                                  # the Shell tab too
        await click(person, SHELL_TAB)                                       # its shell started
        await until(page, f"{TAB_RUNNING} && {IN_TAB_SHELL}", 15)            # drawn, the keys in it
        await person.type("x")                                               # its owner
        await pasted(page, "tab", words())                                   # 20 KB of words
        regions.append("tab")                                                # and its region
    await page.eval(TOGGLE)                                                  # the drawer, its shell started
    await until(page, "window.__ade.state().shell.running && !!(document.activeElement && "
                      "document.activeElement.closest('#shell'))", 15)       # the keys in it
    await person.type("x")                                                   # its owner
    await pasted(page, "drawer", words())                                    # 20 KB of words
    await page.eval(TO_LIST)                                                 # the keys in the list
    await point(page, regions[0], "out")                                     # the pointer away
    return regions                                                           # its regions


async def notches(page, region: str) -> list:
    """A region's place at rest and after three turns (down from where it rests; up for a shell and a subagent's view,
    which rest at their end); the region then turned back to where it rested."""
    down = NOTCH if region in PAGE and region != "agent" else -NOTCH          # from where it rests
    seen = [await place(page, region)]                                       # at rest
    await turn(page, region, down, 3)                                        # three notches
    seen.append(await place(page, region))                                   # where they took it
    await turn(page, region, -down * 1000)                                   # back to where it started
    return seen                                                              # for the figures
