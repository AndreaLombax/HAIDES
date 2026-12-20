"""The folder in the filter's line is not a Tab stop, in headless Chrome at 1440×900 on the fake app with the scene
`folders_offer`. No session is started. A folder chosen by ↓ ↵, the field has the keys; Shift+Tab never puts them
on the folder (its two ways are a press and ⌫ in the empty field), and the folder stays drawn.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_filter_chip_tab.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.test_window import frames, until                              # two frames; a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SHIFT = 8                                                                    # the Shift bit of a key's modifiers
OPEN = "!!document.querySelector('#sessions .filter-folder')"                # the offer drawn
CHIP = "(c => !!c && !c.hidden)(document.querySelector('#sessions .filter-chip'))"  # the folder drawn in the line
WHERE = """({focus: document.activeElement.className, chip: (c => !!c && !c.hidden)(
  document.querySelector('#sessions .filter-chip'))})"""                     # where the keys are; the folder drawn


async def checks(person, _app) -> dict:
    """↓ ↵ chooses the first folder; Shift+Tab from the field."""
    page, seen = person.page, {}                                             # the page; per step
    await unfolded(person)                                                   # the manager
    await person.key("/"); await until(page, OPEN, 5.0)                      # the line, the offer
    await person.key("ArrowDown"); await person.key("Enter")                 # the first folder chosen
    await until(page, CHIP, 5.0); await frames(page); seen["chosen"] = await page.eval(WHERE)  # drawn, field focused
    await person.key("Tab", SHIFT); await frames(page)                       # Shift+Tab from the field
    seen["shift_tab"] = await page.eval(WHERE)                               # where the keys went
    return seen


def test_shift_tab_from_the_field_never_reaches_the_folder_in_the_line(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("folders_offer",), checks)           # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    assert seen["chosen"] == {"focus": "filter-field", "chip": True}         # the setting of the case
    # Catches: the folder a Tab stop (Shift+Tab reaches it, it hides while it holds the keys, ↵ lets it go).
    assert seen["shift_tab"]["focus"] != "filter-chip" and seen["shift_tab"]["chip"] is True
