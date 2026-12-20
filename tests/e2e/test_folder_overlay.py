"""Two places of the new-session panel, in headless Chrome on
the fake app with the scene `folders` (fifteen folders sessions run in) at 1440×900: the completion list, opened by
Tab (never while typing), lies over the block under the field, so the panel is as tall with the list
open as closed and the buttons and the command line stay inside the pane; the dim line, a line of its own under the
field's box, stays on one line, a long folder cut in its middle as the command line is, its whole text in
`data-line` and its hint. The field is clicked and its focus checked before anything is typed. No session is
started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_folder_overlay.py [--shots DIR]
"""
import asyncio                                                               # the pause
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.test_folder_complete import listed, open_new, typed           # the field's helpers
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.folders import LONG                                  # the scene's long folder (made up)

pytestmark = pytest.mark.browser                                             # collected only with --e2e
LONG_SHOWN = "~" + LONG[len("/home/user"):]                                  # as the person reads it
WORK = ["a-made-up-folder-with-a-rather-long-name", "billing", "docs-site", "kiln", "Notes", "notes",
        "old-ledger-tools", "orbit", "quill", "relay", "shop-api", "sprout", "team-ledger-api", "tundra", "zephyr"]
GEOM = """(() => { const q = (s) => document.querySelector(s), r = (e) => e.getBoundingClientRect();
  const pane = r(q('#pane')), body = q('.folder-names .list-body'), room = body && r(body);  // the names' clip
  const names = [...document.querySelectorAll('.folder-list .folder-name')].filter((e) => e.offsetParent && r(e).bottom <= room.bottom + 0.5);
  const last = names.length ? names[names.length - 1] : null, at = last && r(last);
  const hit = at && document.elementFromPoint(at.left + 20, at.top + at.height / 2);
  return {panel: r(q('.panel-new')).height, prompt: r(q('.prompt-box')).top, paneBottom: pane.bottom,
          start: r(q('.panel-new .act.start')).bottom, line: r(q('.panel-new > .launch-line')).bottom,
          open: !q('.folder-list').hidden, names: names.length,
          over: at ? at.bottom > r(q('.prompt-box')).top : null, onTop: hit ? hit.closest('.folder-name') === last : null}; })()"""
SAID = """(e => ({text: e.textContent, line: e.dataset.line, hint: e.title, one: e.scrollWidth <= e.clientWidth,
  height: e.getBoundingClientRect().height}))(document.querySelector('.folder-said'))"""  # the dim line as drawn


async def checks(person, _app) -> dict:
    """The panel closed, then the list open on `~/work/`, then the long folder typed."""
    page, seen = person.page, {}                                             # the page; what was found
    await unfolded(person)                                                   # the manager, 1440×900
    await open_new(person)                                                   # the panel, the focus in the field
    seen["closed"] = await page.eval(GEOM)                                   # nothing typed: no list
    await person.type("~/work/")                                             # the folder the sessions run in
    await asyncio.sleep(0.45)                                                # read: no list while typing
    seen["typing"] = await page.eval("document.querySelector('.folder-list').hidden")
    await person.key("Tab")                                                  # the list, laid over
    seen["names"] = await listed(page, WORK)                                 # the fifteen listed, eight in view
    seen["opened"] = await page.eval(GEOM)                                   # the list open
    await person.shot("overlay-01-fifteen-open")
    await person.key("Escape")                                               # the list closed
    await typed(person, LONG_SHOWN + "/")                                    # the long folder (clicked, focus checked)
    try:                                                                     # read, its whole text kept aside
        await until(page, f"(s => s.line === {json.dumps(LONG_SHOWN)} && s)({SAID})", 5.0)
    except AssertionError:                                                   # not reached: what is drawn is said
        pass
    seen["long"] = await page.eval(SAID)                                     # as drawn
    await person.shot("overlay-02-long-dim-line")
    return seen                                                              # for the assertions


def test_the_list_lies_over_and_its_dim_line_keeps_one_line(tmp_path, request):
    """The panel's height unchanged by the list; the buttons inside the pane; the long folder's line cut in its middle."""
    seen = run_pair(tmp_path, request, ("folders",), checks)                 # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    closed, opened = seen["closed"], seen["opened"]                          # the two states
    assert seen["typing"] is True                                            # no list while typing
    assert seen["names"] == WORK and opened["open"] and opened["names"] == 8  # the list open, eight rows in view
    # Catches: the list pushing the panel past the pane (the buttons and the command line under its edge at 1440×900).
    assert opened["panel"] == closed["panel"] and opened["prompt"] == closed["prompt"]  # nothing under it moved
    assert opened["start"] <= opened["paneBottom"] and opened["line"] <= opened["paneBottom"]  # inside the pane
    # Catches: a list drawn under the block it lies over (the prompt's box over its names).
    assert opened["over"] is True and opened["onTop"] is True
    long = seen["long"]                                                      # the dim line of the long folder
    # Catches: the dim line wrapping to two lines, or cut at its end (the folder's last segment lost).
    assert long["one"] is True and long["height"] <= 24.5 and long["hint"] == LONG_SHOWN
    assert "…" in long["text"] and long["text"].startswith("~/")             # its middle cut
    assert long["text"].endswith("/and-the-session-folder-at-the-end")       # the last segment whole
