"""The pair layout × file pane: `#filepane` and its
gutter `#handle-file` have one owner, `js/layout`, which shows them from `state.view.file` and the narrow rule; the
pane draws inside. A file opened shows both; a window under 1100 px gives the file the centre's place and drops the
gutter; a file closed hides both.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_pair_layout_filepane.py [--shots DIR]
"""
import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SHOWN = ("[!document.getElementById('filepane').hidden, !document.getElementById('handle-file').hidden, "
         "getComputedStyle(document.getElementById('pane')).display !== 'none']")  # pane, gutter, centre
COMMAND = ("fetch('command', {{method: 'POST', headers: {{'Content-Type': 'application/json'}}, "
           "body: JSON.stringify({{name: {!r}, args: {}}})}}).then((r) => r.json())")  # what a click would send


async def pane_checks(person, app) -> dict:
    """Open, narrow, wide, close."""
    seen, page = {}, person.page                                             # what was found; the page
    await unfolded(person, "00000002")                                       # the scene's checkout
    await page.eval(COMMAND.format("open-file", '{path: "Makefile"}'))       # a file opened
    seen["open"] = await until(page, f"(() => {{ const s = {SHOWN}; return s[0] && s; }})()")
    await page.viewport(1000, 900)                                           # under 1100 px
    seen["narrow"] = await until(page, f"(() => {{ const s = {SHOWN}; return !s[2] && s; }})()")
    await page.viewport(1440, 900)                                           # wide again
    seen["wide"] = await until(page, f"(() => {{ const s = {SHOWN}; return s[2] && s; }})()")
    await page.eval(COMMAND.format("close-file", "{}"))                      # closed
    seen["closed"] = await until(page, f"(() => {{ const s = {SHOWN}; return !s[0] && s; }})()")
    return seen                                                              # for the assertions


def test_one_owner_shows_and_hides_the_file_pane(tmp_path, request):
    """Pane and gutter follow the view and the narrow rule together."""
    seen = run_pair(tmp_path, request, ("files",), pane_checks)
    assert seen["open"] == [True, True, True]                                # pane, gutter, centre
    assert seen["narrow"] == [True, False, False]                            # the file takes the centre's place
    assert seen["wide"] == [True, True, True] and seen["closed"] == [False, False, True]
