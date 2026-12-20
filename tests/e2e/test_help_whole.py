"""Help's lines are whole (the final test's walk: 8 of Help's key lines ended in `…` at 1280×800), in headless Chrome
on the fake app with the scene `whole`, at 1280×800 and at 940×620. No session is started.

In Help's own lists (the keys, the commands, the dot's legend, About's line) no `.help-name` and no `.help-what` is
wider than its box (nothing cut, no `…`): a meaning wraps onto the lines it needs, the key's name on its first line;
a row of one line keeps its 24 px. About's rows, which share the classes, are measured by `test_about_notice.py`.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_help_whole.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SIZES = ((1280, 800), (940, 620))                                            # the tests' window, a small one
OPEN = "(document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'help'})), 1)"  # `?`'s action
LISTED = "document.querySelectorAll('.panel-help .help-commands .help-row').length > 20"  # the table drawn
ROWS = """(() => { const sel = ['.help-keys', '.help-commands', '.help-legend'].map((l) => `.panel-help ${l} .help-row:not(.problem)`)
    .concat(['.panel-help .help-row.help-about']).join(', ');
  const line = parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--line-height'));
  return [...document.querySelectorAll(sel)].filter((r) => !r.closest('[hidden]')).map((r) => {
    const n = r.querySelector('.help-name'), w = r.querySelector('.help-what'), b = r.getBoundingClientRect();
    const own = r.parentElement.closest('.help-keys, .help-commands, .help-legend');  // its list, if any
    return {list: own ? ['help-keys', 'help-commands', 'help-legend'].find((c) => own.classList.contains(c)) : 'help-about',
      name: n.innerText, what: w.innerText, height: b.height, lines: Math.round(w.getBoundingClientRect().height / line),
      name_cut: n.scrollWidth > n.clientWidth, what_cut: w.scrollWidth > w.clientWidth || w.scrollHeight > w.clientHeight + 1,
      tops: Math.abs(n.getBoundingClientRect().top - w.getBoundingClientRect().top)}; }); })()"""  # every row, as drawn


async def checks(person, _app) -> dict:
    """Help at each size: every row of its own lists, measured."""
    page, seen = person.page, {}                                             # the page; what was found
    for width, height in SIZES:                                              # each window
        await page.viewport(width, height)                                   # the window
        await page.eval(OPEN)                                                # the help
        await until(page, LISTED)                                            # drawn
        await page.eval("(document.getElementById('panel').scrollTo({top: 0, behavior: 'instant'}), 1)")  # its top
        seen[f"{width}x{height}"] = await page.eval(ROWS)                    # every row
        await person.shot(f"help-whole-{width}x{height}")
        await page.key("Escape")                                             # closed
    return seen                                                              # for the assertions


def test_no_line_of_help_is_cut(tmp_path, request):
    """Each size: nothing cut; the key's name on the first line; one line, 24 px."""
    seen = run_pair(tmp_path, request, ("whole",), checks)                   # one run
    for size, rows in seen.items():                                          # each window
        cut = [r for r in rows if r["name_cut"] or r["what_cut"]]            # what ends in `…` or is clipped
        print(f"{size}: {len(rows)} rows, {len(cut)} cut: {json.dumps(cut, ensure_ascii=False)}")  # before judging
    for size, rows in seen.items():                                          # each window
        assert len(rows) > 40 and {r["list"] for r in rows} == {"help-keys", "help-commands", "help-legend",
                                                                "help-about"}, size  # every list measured
        # Catches: a meaning or a name cut at one line with `…` (the person cannot read what a key does).
        assert [r for r in rows if r["name_cut"] or r["what_cut"]] == [], size
        # Catches: the name drawn in the middle of a two-line meaning, or a one-line row taller or shorter than today.
        assert all(r["tops"] < 0.5 for r in rows), size
        assert {r["height"] for r in rows if r["lines"] == 1} == {24}, size
