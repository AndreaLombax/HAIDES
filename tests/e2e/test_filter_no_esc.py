"""The filter's line carries no `esc` word, in headless Chrome at 1440×900 on the fake app, scene `folders_offer`. No
session is started.

1. (H1) The lens pressed: the line holds no `.filter-esc` and no word `esc`; its `✕` stands at the line's right end
   (its right edge on the line's content edge, ± 1 px), as before; Esc in the field closes the line.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_filter_no_esc.py
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import press_head, run_pair, unfolded                # the fake app, Chrome, the manager; a head press
from tests.e2e.pane_page import settle                                       # a pause
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
LINE = """(() => { const l = document.querySelector('#sessions .filter-line'), x = l.querySelector('.filter-close');
  const r = l.getBoundingClientRect(), edge = r.right - parseFloat(getComputedStyle(l).paddingRight);
  return {esc_el: !!l.querySelector('.filter-esc'), words: l.innerText.split(/\\s+/).filter((w) => w === 'esc').length,
    close_at_end: Math.abs(x.getBoundingClientRect().right - edge) <= 1, last: l.lastElementChild === x}; })()"""
OPEN = "!document.querySelector('#sessions .filter-line').hidden"          # the line drawn


async def checks(person, _app) -> dict:
    """The line opened by the lens, read; then Esc."""
    page, seen = person.page, {}                                             # the page; per case
    await unfolded(person)                                                   # the manager
    await press_head(person, ".filter-ctl"); await until(page, OPEN, 5.0)    # the line, the focus in its field
    seen["line"] = await page.eval(LINE)                                     # as drawn
    await person.key("Escape"); await settle(0.6)                            # Esc in the field
    seen["closed"] = await page.eval(f"!({OPEN})")                           # closed
    return seen


def test_the_filters_line_says_no_esc_and_esc_still_closes_it(tmp_path, request):
    seen = run_pair(tmp_path, request, ("folders_offer",), checks)           # one run
    print(f"seen: {json.dumps(seen)}")                                       # every value, before any is judged
    # Catches: the `esc` word drawn on the line, the `✕` moved from its end, an Esc that no longer closes it.
    assert seen["line"] == {"esc_el": False, "words": 0, "close_at_end": True, "last": True}
    assert seen["closed"] is True
