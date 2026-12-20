"""The folders beyond the six, one press away and one press back, in headless Chrome on the fake app, scene
`folders_many` (eight folders, one row each). No session is started.

1. (D1) The lens pressed: six folder lines, then one line `chevron-right` `2 more folders`; a press on it draws the
   eight in the offer's order, then the same line as `chevron-down` `fewer folders`; a second press draws six again. The
   six lines, the small step and the line itself keep their nodes throughout: only the two lines of the rest come and go.
2. (D2) The keys, from the field: ↓ from the last folder line reaches the line (the keys' `chosen`), ↵ unfolds, ↓ past
   it selects the first row, ↑ from the first row comes back to it, ↵ folds, ↑ goes to the sixth folder line.
3. (D3) `count()` in step with what stands before the rows, folded and unfolded; in a short window the first row
   selected by ↓ from the line is brought into view, in both states.
4. (D4) Unfolded, Esc and the line opened again: folded. Unfolded, a folder of the rest pressed: its rows alone, its
   name in the line; ⌫ lets it go and the offer comes back as it was, unfolded.
5. (D5) The line under the pointer stands on a session row's band, its words and icon dim (never the accent), the icon
   16 px as a folder line's, in `haides` and `haides-light`.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_folders_more.py
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command; a pause
from tests.e2e.settings_page import click                                    # a real press on an element
from tests.e2e.test_folders_hover import ROW, under                          # a row's band, the probe
from tests.e2e.test_folders_steady import KEEP, OPEN, SAME, STEP             # the nodes kept; `count()` in step
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.folders_offer import MANY                            # the eight folders, in the offer's order

pytestmark = pytest.mark.browser                                             # collected only with --e2e
MORE = "#sessions .filter-folders-more"                                      # the line that folds and unfolds
SEEN = """(() => { const m = document.querySelector('#sessions .filter-folders-more');
  return {lines: [...document.querySelectorAll('#sessions .filter-folder')].map((e) => e.dataset.path),
    lit: [...document.querySelectorAll('#sessions .filter-folder')].map((e) => e.classList.contains('chosen')),
    more: m ? [m.textContent, (m.querySelector('.icon') || {dataset: {}}).dataset.icon || null, m.classList.contains('chosen')] : null,
    after: m ? (m.previousElementSibling || {dataset: {}}).dataset.path || null : null,
    selected: window.__ade.state().view.selected, folder: window.__ade.state().view.only_folder,
    rows: [...document.querySelectorAll('#sessions .row[data-key]')].map((r) => r.dataset.key),
    chip: (c => c && !c.hidden ? c.textContent : null)(document.querySelector('#sessions .filter-chip'))}; })()"""
FIRST_IN_VIEW = """(() => { const b = document.querySelector('#sessions .list-body').getBoundingClientRect();
  const r = document.querySelector('#sessions .row.selected'); if (!r) return null; const x = r.getBoundingClientRect();
  return x.top >= b.top - 1 && x.bottom <= b.bottom + 1; })()"""              # the selected row wholly in view


async def seen(page) -> dict:
    """The offer as drawn now."""
    return await page.eval(SEEN)                                             # one read


async def presses(person, _app) -> dict:
    """D1 and D4."""
    page, out = person.page, {}                                              # the page; per case
    await unfolded(person)                                                   # the manager
    await person.key("/"); await until(page, OPEN, 5.0); await settle(0.4)   # the offer
    out["folded"] = await seen(page); await page.eval(KEEP)                  # its nodes from now on
    await click(person, MORE); await settle(0.4)                             # unfolded
    out["unfolded"] = {**await seen(page), **await page.eval(SAME)}
    await person.shot("folders-more-01-unfolded")
    await click(person, MORE); await settle(0.4)                             # folded again
    out["refolded"] = {**await seen(page), **await page.eval(SAME)}
    await click(person, MORE); await settle(0.4)                             # unfolded, then the line closed
    await person.key("Escape"); await settle(0.6); await person.key("/"); await until(page, OPEN, 5.0); await settle(0.4)
    out["reopened"] = await seen(page)                                       # folded by the close
    await click(person, MORE); await settle(0.4)                             # unfolded
    await click(person, "#sessions .filter-folder", "made-up-place-8"); await until(page, "window.__ade.state().view.only_folder", 5.0)
    await settle(0.4); out["rest_chosen"] = await seen(page)                 # its rows alone
    await person.key("Backspace"); await until(page, OPEN, 5.0); await settle(0.4)  # let go, the line open
    out["let_go"] = await seen(page)                                         # as it was: unfolded
    return out


def test_a_press_unfolds_every_folder_and_a_second_folds_back(tmp_path, request):
    """Every value read once, then judged."""
    out = run_pair(tmp_path, request, ("folders_many",), presses)            # one run
    print(f"seen: {json.dumps(out, ensure_ascii=False)}")                    # every value, before any is judged
    six, eight = list(MANY[:6]), list(MANY)                                  # in the offer's order
    # Catches (D1): a line that is not pressable, the rest drawn out of order or after the line, other lines made anew.
    assert out["folded"]["lines"] == six and out["folded"]["more"] == ["2 more folders", "chevron-right", False]
    u = out["unfolded"]                                                      # every folder
    assert u["lines"] == eight and u["more"] == ["fewer folders", "chevron-down", False] and u["after"] == MANY[7]
    assert u["made"] == ["filter-folder", "filter-folder"] and len(out["refolded"]["made"]) == 0
    assert out["refolded"]["lines"] == six and out["refolded"]["same"] is True
    # Catches (D4): an unfolded offer that outlives the line; a folder of the rest that cannot be chosen; a fold lost
    # when a folder is chosen and let go.
    assert out["reopened"]["lines"] == six and out["reopened"]["more"][0] == "2 more folders"
    r = out["rest_chosen"]                                                   # made-up-place-8 alone
    assert r["folder"] == "~/made-up-place-8" and r["rows"] == ["000000b8"] and r["chip"] == "made-up-place-8"
    assert out["let_go"]["lines"] == eight and out["let_go"]["more"][0] == "fewer folders"


async def by_keys(person, _app) -> dict:
    """D2 and D3."""
    page, out = person.page, {}                                              # the page; per case
    await unfolded(person)                                                   # the manager
    await page.viewport(1440, 420)                                           # a short window: the list scrolls
    await person.key("/"); await until(page, OPEN, 5.0); await settle(0.4)   # the field has the keys
    for _ in range(7):                                                       # six lines, then the line
        await person.key("ArrowDown"); await settle(0.15)
    out["on_more"] = await seen(page)
    out["step_folded"] = await page.eval(STEP)                               # before the rows, folded
    await person.key("Enter"); await settle(0.4)                             # unfolded
    out["entered"] = await seen(page)
    out["step_unfolded"] = await page.eval(STEP)                             # before the rows, unfolded
    await person.key("ArrowDown"); await settle(0.6)                         # the first row
    out["past"] = {**await seen(page), "in_view": await page.eval(FIRST_IN_VIEW)}
    await person.key("ArrowUp"); await settle(0.3)                           # back to the line
    out["back"] = await seen(page)
    await person.key("Enter"); await settle(0.4)                             # folded
    out["folded"] = await seen(page)
    await person.key("ArrowDown"); await settle(0.6)                         # the first row, folded
    out["past_folded"] = {"selected": (await seen(page))["selected"], "in_view": await page.eval(FIRST_IN_VIEW)}
    await person.key("ArrowUp"); await settle(0.3); await person.key("ArrowUp"); await settle(0.3)  # the line, the sixth
    out["sixth"] = await seen(page)
    return out


def test_the_keys_reach_the_line_and_the_rows_stay_in_step(tmp_path, request):
    """Every value read once, then judged."""
    out = run_pair(tmp_path, request, ("folders_many",), by_keys)            # one run
    print(f"seen: {json.dumps(out, ensure_ascii=False)}")                    # every value, before any is judged
    first = out["past"]["rows"][0]                                           # the list's first row
    # Catches (D2): ↓ stuck on the sixth line, ↵ that does nothing on the line, ↓ that never leaves it, ↑ lost.
    assert out["on_more"]["more"][2] is True and not any(out["on_more"]["lit"])
    assert out["entered"]["more"][:3] == ["fewer folders", "chevron-down", True] and len(out["entered"]["lines"]) == 8
    assert out["past"]["selected"] == first and out["past"]["more"][2] is False
    assert out["back"]["more"][2] is True and out["folded"]["more"][:3] == ["2 more folders", "chevron-right", True]
    assert out["sixth"]["lit"] == [False] * 5 + [True] and out["sixth"]["more"][2] is False
    # Catches (D3): `count()` blind to the line or to the rest, a selected row revealed at the wrong place.
    assert out["step_folded"] == [8, 8] and out["step_unfolded"] == [10, 10]
    assert out["past"]["in_view"] is True and out["past_folded"] == {"selected": first, "in_view": True}


async def the_rest(person, _app) -> dict:
    """D5: the line of the rest under the pointer, in both palettes."""
    page, out = person.page, {}                                              # the page; per palette
    await unfolded(person)                                                   # the manager
    await person.key("/"); await until(page, OPEN, 5.0); await settle(0.4)   # the offer
    for name in ("haides", "haides-light"):                                  # the two of the brief
        assert (await command(page, "palette", {"name": name}))["ok"]; await settle(0.6)
        out[name] = {"row": await under(page, ROW), "more": await under(page, MORE)}
    return out


def test_the_line_of_the_rest_is_lit_as_a_folder_line_and_stays_dim(tmp_path, request):
    """Every value read once, then judged."""
    out = run_pair(tmp_path, request, ("folders_many",), the_rest)           # one run
    print(f"seen: {json.dumps(out, ensure_ascii=False)}")                    # every value, before any is judged
    for name in ("haides", "haides-light"):                                  # each palette
        row, more = out[name]["row"], out[name]["more"]                      # under the pointer
        # Catches (D5): a line of the rest with no band, words or icon not dim, the accent, an icon of another size.
        assert more["on"]["ground"] == row["on"]["ground"] and more["cursor"] == "pointer", name
        assert more["color"] == more["dim"] and more["icon"] == [more["dim"], 16, 16], name
