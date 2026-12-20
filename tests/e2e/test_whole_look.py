"""The look of the whole window, on the fake app with the scene `whole` at the
drawn 1440×900: the bar balanced (the person's word, rather than a share of 3 to 2): the guide's Files tree,
which fits, takes what its rows need, and Sessions' list, which does not, takes the rest; a palette's name has its first letter raised; the
pane's outline is blue on the Diff tab with «Coloured labels» on, and none in the quiet default. No
session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_whole_look.py [--shots DIR]
"""
import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.test_settings import click                                    # a real click
from tests.e2e.settings_page import unfold                                   # a folding row opened
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
LISTS = ("(() => { const h = (s) => document.querySelector(s).getBoundingClientRect().height;"
         " const tree = document.querySelector('#files .tree > .list-body'), lines = [...tree.children];"
         " const lines_h = lines.length ? lines[lines.length - 1].getBoundingClientRect().bottom"
         " - lines[0].getBoundingClientRect().top : 0;"
         " const dividers = [...document.querySelectorAll('#bar > .bar-divider')].filter((d) => !d.hidden)"
         ".reduce((a, d) => a + d.getBoundingClientRect().height, 0);"
         " return {tree: [Math.round(h('#files .tree > .list-body') * 10) / 10, Math.round(lines_h * 10) / 10],"
         " tree_more: !document.querySelector('#files .tree > .list-more').hidden,"
         " sessions_over: document.querySelector('#sessions .rows').classList.contains('list-overflow'),"
         " left: Math.round((h('#bar') - dividers - h('#sessions') - h('#files') - h('#artifacts')) * 10) / 10}; })()")
                                                                             # the tree's room and its lines' height;
                                                                             # Sessions overflowing; the room left
ROLE = ("((name) => { const d = document.createElement('div'); d.style.color = `var(--${name})`; document.body.append(d); "
        "const c = getComputedStyle(d).color; d.remove(); return c; })")     # a role variable as the page draws it


async def look_checks(person, app) -> dict:
    """The lists' heights, the Diff tab's outline, the palettes' names."""
    seen, page = {}, person.page                                             # what was found; the page
    await unfolded(person, "0000000d")                                       # the look's third row
    await until(page, "!!document.querySelector('#files .tree-line')")      # its tree drawn
    seen["lists"] = await page.eval(LISTS)                                   # Sessions' rows' room, the tree's
    seen["quiet"] = await page.eval("getComputedStyle(document.getElementById('pane')).borderTopWidth")  # no outline
    await page.eval("fetch('command', {method: 'POST', headers: {'Content-Type': 'application/json'}, "
                    "body: JSON.stringify({name: 'colours', args: {value: 'coloured'}})})")  # the coloured labels
    await until(page, "document.documentElement.dataset.colours === 'coloured'")  # drawn
    seen["outline"] = await page.eval("((p) => getComputedStyle(p).borderTopColor)(document.getElementById('pane'))")
    seen["purple"] = await page.eval(f"{ROLE}('purple')")                    # the Session tab's outline
    await page.eval("fetch('command', {method: 'POST', headers: {'Content-Type': 'application/json'}, "
                    "body: JSON.stringify({name: 'tab', args: {tab: 'diff'}})})")  # the Diff tab
    seen["diff_outline"] = await until(page, "((p) => { const c = getComputedStyle(p).borderTopColor; "
                                             f"return c !== {seen['purple']!r} && c; }})(document.getElementById('pane'))")
    seen["blue"] = await page.eval(f"{ROLE}('blue')")                        # the role it must be
    await click(person, ".menu-settings")                                    # the settings panel
    await unfold(person, "Theme")                                            # the palettes, closed at opening
    seen["names"] = await until(page, "(() => { const n = [...document.querySelectorAll('.settings-themes "
                                      ".settings-name')].map((e) => e.innerText); return n.length && n; })()")
    return seen                                                              # for the assertions


def test_the_lists_split_and_the_names_raised(tmp_path, request):
    """The balance between the lists; `Haides`, `Haides-light`, `Dark`, `Light`; blue on Diff."""
    seen = run_pair(tmp_path, request, ("whole",), look_checks)
    lists = seen["lists"]                                                    # px
    # Catches: a split that does not follow the balance: the tree given more or less than its lines (a blank under
    # them, a line cut, its `… n more`), Sessions not the one that overflows, or room left unused under the sections.
    assert abs(lists["tree"][0] - lists["tree"][1]) <= 1 and lists["tree_more"] is False, lists
    assert lists["sessions_over"] is True and 0 <= lists["left"] < 1, lists
    assert seen["quiet"] == "0px"                                            # quiet: no outline
    assert seen["outline"] == seen["purple"] and seen["diff_outline"] == seen["blue"]  # with «Coloured labels» on
    assert seen["names"] == ["Haides", "Haides-light", "Dark", "Light"]          # the first letter raised by the sheet
