"""The pair links × terminal: a candidate that runs over
rows the widget wrapped is read whole. With the file pane open the terminal is narrower and a typed line wraps; a
Shift+click on either part of a wrapped path or address sends the whole of it.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_pair_links_wrap.py [--shots DIR]
"""
import pytest                                                                # the `browser` marker

from tests.e2e.cdp import SHIFT                                              # modifier bits
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.test_files import opened_address                              # what the fake browser was handed
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
ADDRESS, PATH = "https://example.org/made-up/wrapped/x", "billing/config/loader.py"  # what is typed


async def wrapped_checks(person, app) -> dict:
    """A line typed so that the address straddles a row's end, then another so that the path does; a Shift+click
    on the address's second part and on the path's first part."""
    seen, page = {}, person.page                                             # what was found; the page
    await unfolded(person, "00000002")                                       # the row with the scene's checkout
    await person.click_cell(2, 2)                                            # this page owns the terminal
    cols = (await page.eval("window.__ade.size()"))["cols"]                  # the grid's width now
    await person.type("a" * (cols - 12) + " " + ADDRESS + "\n")              # the address cut after 11 characters
    screen = await person.wait_screen(lambda s: "wrapped/x" in s)            # drawn, wrapped
    rows = screen.split("\n")                                                # the visible rows
    tail = next(i for i, text in enumerate(rows) if text.startswith("mple.org/made-up"))  # the address's second row
    at = len(rows[tail])                                                     # cat's raw line feed keeps the column
    await person.type("b" * (cols - 9 - at) + " " + PATH + ":12\n")          # the path cut after `billing/`
    screen = await person.wait_screen(lambda s: "loader.py:12" in s)         # drawn, wrapped
    rows = screen.split("\n")                                                # the visible rows again
    await person.click_cell(3, tail, SHIFT)                                  # on the address's second part
    seen["address"] = await opened_address(app)                              # what the fake browser was handed
    head = next(i for i, text in enumerate(rows) if text.endswith(" billing/"))  # the path's first row
    await person.click_cell(cols - 3, head, SHIFT)                           # on its first part
    seen["path"] = await until(page, "window.__ade.state().view.file")       # opened in the pane
    await person.shot("pair-links-wrapped")
    return seen                                                              # for the assertions


def test_a_candidate_cut_by_a_wrap_is_read_whole(tmp_path, request):
    """The address and the path, each clicked on one part of a wrapped run."""
    seen = run_pair(tmp_path, request, ("files",), wrapped_checks)
    assert seen["address"] == ADDRESS and seen["path"] == PATH               # whole, never cut at the row's end
