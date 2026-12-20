"""The Diff tab's touched paths that git shows no change for, folded at the end of the first index, in headless Chrome
at 1440×900 on the fake app (the scene `diff_listed`: the scene `diff` whose session also edited `ignored.log` and
`/elsewhere/x.py`). It starts no session; selecting the row attaches the fake app's `cat`.

L1. The index holds the changed files only, then ONE line `2 touched, no change now`; no touched row is drawn; a press
    opens the two rows (dim, no «no diff» tag) and the dim line of why, verbatim; a press on the inside row opens the
    file pane, one on the outside row nothing; a second press on the line folds it.
L2. (scene `diff`) With nothing touched outside git's answer there is no such line.
L3. The line and the rows are dim and 24 px high.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_diff_listed.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome
from tests.e2e.test_diff import guide_diff                                   # the guide's Diff tab, drawn
from tests.e2e.test_settings import click                                    # a real click on an element
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
WHY = ("Touched by this session; git shows no change now: committed since, changed back, ignored by git, or outside "
       "this checkout.")                                                     # the dim line, verbatim
INDEX = """(() => { const i = document.querySelector('#diff-tab .diff-index'); if (!i) return null;
  const dim = (() => { const s = document.createElement('span'); s.style.color = 'var(--dim)'; document.body.append(s);
    const c = getComputedStyle(s).color; s.remove(); return c; })();
  const box = (e) => (r => [r.top, r.height])(e.getBoundingClientRect());
  const line = i.querySelectorAll('.diff-listed-line'), rows = [...i.querySelectorAll('.diff-entry.listed')];
  const why = i.querySelector('.diff-listed-why');
  return {changed: i.querySelectorAll('.diff-entry:not(.listed)').length, lines: line.length,
    words: line.length ? line[0].innerText.trim() : null, line_dim: line.length ? getComputedStyle(line[0]).color === dim : null,
    line_h: line.length ? box(line[0])[1] : null, last: i.lastElementChild && i.lastElementChild.className,
    rows: rows.map((r) => [r.innerText.trim(), getComputedStyle(r).color === dim, box(r)[1], r.querySelectorAll('.tag').length]),
    why: why && why.innerText, why_dim: why && getComputedStyle(why).color === dim}; })()"""  # the index as drawn
FILE = "window.__ade.state().view.file"                                      # the file pane's path, as pushed


async def folded_and_open(person, _app) -> dict:
    """The guide's Diff tab; the line folded, opened, a press on each row, folded again."""
    page, seen = person.page, {}                                             # the page; per step
    await guide_diff(person)                                                 # the manager, the Diff tab drawn
    seen["folded"] = await until(page, f"(i => i && i.lines === 1 && i)({INDEX})", 10.0)  # the line drawn
    await person.shot("diff-listed-01-folded")
    await click(person, ".diff-listed-line")                                 # opened
    seen["open"] = await until(page, f"(i => i.rows.length === 2 && i)({INDEX})", 5.0)  # the rows and why
    await person.shot("diff-listed-02-open")
    await click(person, ".diff-entry.listed", "/elsewhere/x.py")             # outside the checkout
    seen["outside"] = await page.eval(FILE)                                  # nothing opened
    await click(person, ".diff-entry.listed", "ignored.log")                 # inside it
    seen["inside"] = await until(page, f"{FILE} === 'ignored.log' && {FILE}", 5.0)  # the file pane
    await page.eval("(document.dispatchEvent(new KeyboardEvent('keydown', {key: 'Escape'})), 1)")  # nothing more
    await click(person, ".diff-listed-line")                                 # folded again
    seen["again"] = await until(page, f"(i => i.rows.length === 0 && i)({INDEX})", 5.0)
    return seen                                                              # for the assertions


def test_the_touched_paths_fold_into_one_line_at_the_index_end(tmp_path, request):
    """L1 and L3 in one run."""
    seen = run_pair(tmp_path, request, ("diff_listed",), folded_and_open)    # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value
    folded, opened = seen["folded"], seen["open"]                            # the two states
    # Catches: touched rows drawn among the changed files, a line elsewhere than the index's end, or other words.
    assert (folded["changed"], folded["rows"], folded["words"], folded["last"]) == (7, [], "2 touched, no change now",
                                                                                   "diff-listed")
    # Catches: rows that keep the «no diff» tag, a missing or reworded line of why, or rows not dim or not 24 px.
    assert opened["rows"] == [["ignored.log", True, 24, 0], ["/elsewhere/x.py", True, 24, 0]]
    assert (opened["why"], opened["why_dim"], folded["line_dim"], folded["line_h"]) == (WHY, True, True, 24)
    # Catches: a path outside the checkout opened, the inside one not, or a line that cannot fold again.
    assert seen["outside"] is None and seen["inside"] == "ignored.log" and seen["again"]["lines"] == 1


async def nothing_touched(person, _app) -> dict:
    """The scene `diff`: its index as drawn."""
    await guide_diff(person)                                                 # the Diff tab
    return await until(person.page, f"(i => i && i.changed && i)({INDEX})", 10.0)  # drawn


def test_no_line_when_nothing_is_touched_outside_gits_answer(tmp_path, request):
    """L2."""
    seen = run_pair(tmp_path, request, ("diff",), nothing_touched)           # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value
    # Catches: an empty «0 touched» line drawn for nothing.
    assert (seen["lines"], seen["rows"]) == (0, [])
