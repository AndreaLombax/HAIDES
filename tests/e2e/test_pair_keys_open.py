"""The pair keys × Files and Diff tab: `o`, with the focus in the bar, opens the
highlighted file — the file line the pointer rests on in the Files tree or in the Diff tab — by sending
`open-file` with its path in the checkout; with none highlighted it says so.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_pair_keys_open.py [--shots DIR]
"""
import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
COMMAND = ("fetch('command', {{method: 'POST', headers: {{'Content-Type': 'application/json'}}, "
           "body: JSON.stringify({{name: {!r}, args: {}}})}}).then((r) => r.json())")  # what a click would send


async def rest_on(person, selector: str) -> None:
    """The pointer moved onto the middle of `selector`'s element (no click), the focus out of the terminal."""
    page = person.page                                                       # page 1
    x, y = await page.eval(f"(() => {{ const r = document.querySelector({selector!r}).getBoundingClientRect(); "
                           "return [r.left + r.width / 2, r.top + r.height / 2]; })()")  # its middle
    await page.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y})  # resting there
    await page.eval("document.activeElement && document.activeElement.blur()")  # the keys go to the page


async def open_checks(person, app) -> dict:
    """`o` with nothing highlighted; on a tree file; on a Diff tab entry."""
    seen, page = {}, person.page                                             # what was found; the page
    await unfolded(person, "00000002")                                       # the scene's checkout
    await until(page, "!!document.querySelector(\"#files .tree-line[data-path='Makefile']\")")  # listed
    await page.eval("document.activeElement && document.activeElement.blur()")  # the keys go to the page
    await person.key("o")                                                    # nothing highlighted
    seen["none"] = await until(page, "document.querySelector('#keymenu .said').innerText")  # said
    await rest_on(person, "#files .tree-line[data-path='Makefile']")         # a tree file
    await person.key("o")                                                    # open it
    seen["tree"] = await until(page, "window.__ade.state().view.file")       # its path in the checkout
    await page.eval(COMMAND.format("tab", '{tab: "diff"}'))                  # the Diff tab
    await until(page, "!!document.querySelector('#diff-tab .diff-other')")   # its second group's line
    await page.eval("document.querySelector('#diff-tab .diff-other').click()")  # opened on this page
    entry = "#diff-tab .diff-entry[title='docs/config.md']"                  # an entry of it
    await until(page, f"!!document.querySelector({entry!r})")                # drawn
    await rest_on(person, entry)                                             # resting on it
    await person.key("o")                                                    # open it
    seen["diff"] = await until(page, "window.__ade.state().view.file === 'docs/config.md' && "
                                     "window.__ade.state().view.file")       # opened
    return seen                                                              # for the assertions


def test_o_opens_the_highlighted_file(tmp_path, request):
    """`o` said with nothing highlighted, then a tree file and a Diff tab entry opened."""
    seen = run_pair(tmp_path, request, ("files",), open_checks)
    assert seen["none"] == "open: no file is highlighted: rest the pointer on one in Files or the Diff tab"
    assert seen["tree"] == "Makefile" and seen["diff"] == "docs/config.md"  # each in the checkout
