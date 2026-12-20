"""Two gaps and one guard at the settings in use: dark, Hack Nerd
Font Mono 12, zoom 90, round corners, a window of 1920×1080, in headless Chrome on the fake app.

- **A cut name keeps a gap before its dot, a cut second line before its counts** (scene `gaps`): the ellipsis ends at
  least `--s8` (7 px at 90 %) before the dot's left edge, and before the counts' left edge. With no gap: 0 px.
- **`… n more` under a list outside the bar begins where the list's text begins**, within 1 px: the new-session
  panel's folder table (scene `folders`), its completion list (scene `field`, `~/nine/` then Tab), the strip's list
  (scene `strip`, its `… n more` clicked) and the help panel's list of commands (scene `whole`). Off by 25 px if the
  hint's text stands 36 px in and the rows' text 11 px in.
- **The bar's lists keep their hint's indent** (scene `whole`, a guard): 36 px at 90 % (40 at 100 %), where
  a row's name begins.
- **The command line stays on the buttons' line** (scene `folders`, the long folder chosen; a guard): the
  tops of the three texts equal, the folder cut in its middle, one line.
No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_gaps.py [--shots DIR]
"""
import asyncio                                                               # pauses for the sheets

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import click_listed                                 # a row's click
from tests.e2e.test_files import click                                       # a real click on an element
from tests.e2e.test_folder_field import fresh                                # the field clicked, emptied, typed
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.gaps import LONG_NAME, LONG_WHERE                    # the two rows the bar cuts
from tests.fakes.scenes.strip import MANY                                    # the row with 207 subagents

pytestmark = pytest.mark.browser                                             # collected only with --e2e
COMMAND = ("fetch('command', {{method: 'POST', headers: {{'Content-Type': 'application/json'}}, "
           "body: JSON.stringify({{name: {!r}, args: {}}})}}).then((r) => r.json())")  # what a click would send
IN_USE = (("palette", "{name: 'dark'}"), ("font", "{family: 'Hack Nerd Font Mono'}"), ("size", "{px: 12}"),
          ("zoom", "{percent: 90}"), ("corners", "{value: 'round'}"))        # the settings in use
FRAMES = "new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(() => r(1))))"  # laid out, drawn
TEXT_LEFT = "(e => { const r = document.createRange(); r.selectNodeContents(e); return r.getBoundingClientRect().left; })"
GAP = """((key) => { const row = document.querySelector(`#sessions .row[data-key="${key}"]`);
  const box = (s) => row.querySelector(s).getBoundingClientRect(), cut = (s) => { const e = row.querySelector(s);
    return e.scrollWidth > e.clientWidth; };
  return { name: [cut('.name'), box('.dot').left - box('.name').right],
           where: [cut('.where'), box('.counts').width > 0, box('.counts').left - box('.where').right] }; })"""
HINT = f"""((list, row) => {{ const l = document.querySelector(list), more = l.querySelector('.list-more');
  const first = [...l.querySelectorAll(row)].find((e) => !e.hidden && e.offsetParent);
  return more && !more.hidden && first ? [more.textContent, {TEXT_LEFT}(more), {TEXT_LEFT}(first)] : null; }})"""
INDENT = """(() => { const name = document.querySelector('#sessions .row .name'), row = name.closest('.row');
  const pad = (s) => { const e = document.querySelector(s); return e ? getComputedStyle(e).paddingLeft : null; };
  return { hints: [...document.querySelectorAll('#bar .list-more')].filter((e) => !e.closest('.wt-list'))
                    .map((e) => getComputedStyle(e).paddingLeft),
           name: name.getBoundingClientRect().left - row.getBoundingClientRect().left,
           wt: [pad('#files .wt-list .list-more'), pad('#files .tree .list-body')] }; })()"""  # W: the worktrees' own
LINE = """(() => { const q = (s) => document.querySelector(s), el = q('.panel-new > .launch-line');
  const top = (e) => { const r = document.createRange(); r.selectNodeContents(e); return Math.round(r.getBoundingClientRect().top * 2) / 2; };
  return { tops: [top(q('.panel-new > .act.start')), top(q('.panel-new > .act.cancel')), top(el)], text: el.textContent,
    under: el.getBoundingClientRect().top >= q('.panel-new > .act.start').getBoundingClientRect().bottom,
    one: (r => { r.selectNodeContents(el); return r.getClientRects().length; })(document.createRange()) === 1
      && el.scrollWidth <= el.clientWidth }; })()"""                        # its text on one line, whole in its box
NEW = "(document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'new'})), 1)"  # `+`


async def in_use(person, row: "str | None" = None) -> None:
    """The manager unfolded (`row` clicked when given), the window at 1920×1080, the settings in use."""
    page = person.page                                                       # the page
    await unfolded(person, row)                                              # the wings, the focus in the list
    await page.viewport(1920, 1080)                                          # the person's window
    for name, args in IN_USE:                                                # each setting, as the panel sends it
        await page.eval(COMMAND.format(name, args))
    await until(page, "(v => v.zoom === 90 && v.size === 12 && v.corners === 'round' && v.palette === 'dark')"
                      "(window.__ade.state().settings.values)")
    await asyncio.sleep(0.8)                                                 # the sheets apply
    await page.eval(FRAMES)                                                  # drawn


async def rows(person, _app) -> dict:
    """The two cut rows of the scene `gaps`, the long second line once its counts are drawn."""
    page = person.page                                                       # the page
    await in_use(person)                                                     # the settings in use
    await page.eval(COMMAND.format("select", f"{{session: {LONG_WHERE!r}}}"))  # its counts follow the selection
    await until(page, f"!!document.querySelector('#sessions .row[data-key=\"{LONG_WHERE}\"] .counts .added')", 20)
    await page.eval(FRAMES)                                                  # drawn
    await person.shot("gaps-rows")
    return {"name": await page.eval(f"{GAP}({LONG_NAME!r})"), "where": await page.eval(f"{GAP}({LONG_WHERE!r})")}


def test_a_cut_name_and_a_cut_second_line_keep_a_gap(tmp_path, request):
    """Row 16: the ellipsis never touches the dot or the counts."""
    seen = run_pair(tmp_path, request, ("gaps",), rows)                      # one run
    cut, gap = seen["name"]["name"]                                          # the long name
    # Catches: a cut name whose ellipsis touches its dot (0 px).
    assert cut and gap >= 7 - 0.01, seen
    cut, counted, gap = seen["where"]["where"]                               # the long second line
    # Catches: a cut second line whose ellipsis touches its counts (0 px).
    assert cut and counted and gap >= 7 - 0.01, seen


async def folders(person, _app) -> dict:
    """The folder table's hint; the command line with the long folder chosen (the scene `folders`)."""
    page, seen = person.page, {}                                             # the page; what was found
    await in_use(person)                                                     # the settings in use
    await page.eval(NEW)                                                     # the new-session panel
    await until(page, "!!document.querySelector('.panel-new .folders .folder')")  # its table filled
    await page.eval(FRAMES)                                                  # drawn
    seen["table"] = await page.eval(f"{HINT}('.panel-new .folders', '.folder')")
    for _ in range(4):                                                       # down to the long folder's row
        await person.key("ArrowDown")
    await page.eval(FRAMES)                                                  # cut again, drawn
    await asyncio.sleep(0.3)                                                 # the middle cut settles
    seen["line"] = await page.eval(LINE)                                     # the command line
    await person.shot("gaps-folders")
    return seen                                                              # for the assertions


async def completion(person, _app) -> dict:
    """The completion list's hint at `~/nine/` then Tab (the scene `field`)."""
    page = person.page                                                       # the page
    await in_use(person)                                                     # the settings in use
    await page.eval(NEW)                                                     # the new-session panel
    await until(page, "!!document.querySelector('.panel-new .other-box')")   # open
    await fresh(person, "~/nine/")                                           # typed in the field
    await person.key("Tab")                                                  # the list opens
    await until(page, "!document.querySelector('.folder-list').hidden")
    await page.eval(FRAMES)                                                  # drawn
    await person.shot("gaps-completion")
    return {"list": await page.eval(f"{HINT}('.folder-names', '.folder-name')")}


async def strip(person, _app) -> dict:
    """The strip's list's hint on the row with 207 subagents (the scene `strip`)."""
    page = person.page                                                       # the page
    await in_use(person)                                                     # the settings in use
    await click_listed(person, MANY)                                         # its live terminal and its strip
    await until(page, "window.__ade.state().panels.strip.length && !!document.querySelector('#strip .more:not([hidden])')", 15)
    await asyncio.sleep(0.6)                                                 # the line laid out
    await click(person, "#strip .more")                                      # «… n more»
    await until(page, "!document.querySelector('#strip .strip-list').hidden")
    await page.eval(FRAMES)                                                  # drawn
    await person.shot("gaps-strip")
    return {"list": await page.eval(f"{HINT}('#strip .strip-list', '.strip-row')")}


async def whole(person, _app) -> dict:
    """The bar's hints' indent, and the help panel's list of commands (the scene `whole`)."""
    page, seen = person.page, {}                                             # the page; what was found
    await in_use(person)                                                     # the settings in use
    seen["indent"] = await page.eval(INDENT)                                 # the bar's three lists
    await page.eval("document.getElementById('sessions').focus()")          # a key of the list
    await person.type("?")                                                   # the help panel
    await until(page, "!!document.querySelector('.help-commands .help-row')")
    await page.eval(FRAMES)                                                  # drawn
    seen["help"] = await page.eval(f"{HINT}('.help-commands', '.help-row')")
    await person.shot("gaps-help")
    return seen                                                              # for the assertions


@pytest.mark.parametrize("scene, checks, key", [("folders", folders, "table"), ("field", completion, "list"),
                                                ("strip", strip, "list"), ("whole", whole, "help")])
def test_the_hint_under_a_list_outside_the_bar_lines_up_with_its_text(tmp_path, request, scene, checks, key):
    """Row 17: the folder table, the completion list, the strip's list, the help panel's commands; with them the two
    guards (the bar's indent, the command line), each judged on its own so that a red hint hides neither."""
    seen = run_pair(tmp_path, request, (scene,), checks)                     # one run
    print(f"seen: {seen}")                                                   # the evidence, in the log
    wrong = []                                                               # what is off, by name
    words, hint, text = seen[key]                                            # the hint and the rows' text
    # Catches (row 17): `… n more` indented 40 px × zoom under rows padded 12 (25 px off at 90 %).
    if not (words.startswith("… ") and abs(hint - text) <= 1):
        wrong.append(("hint", seen[key]))
    if scene == "whole":                                                     # the bar's three lists
        # Catches: the bar's hint moved with the others (it lines up with the numbered rows' names, 12 + 28).
        if not (seen["indent"]["hints"] == ["36px", "36px", "36px"] and seen["indent"]["name"] == 36):
            wrong.append(("bar indent", seen["indent"]))
        # Catches (the last push, W): the worktree list under the Files head taking the bar's indent (36 px under
        # rows padded 12) instead of its own rows' text, as the tree's rows are padded.
        if not (seen["indent"]["wt"][0] and seen["indent"]["wt"][0] == seen["indent"]["wt"][1]):
            wrong.append(("worktree list indent", seen["indent"]))
    if scene == "folders":                                                   # the command line
        line = seen["line"]                                                  # with the long folder chosen
        # Catches (at the settings in use): the line wrapped or off its own row under
        # the buttons, or the folder not cut in its middle.
        if not (line["tops"][0] == line["tops"][1] < line["tops"][2] and line["under"] and line["one"]
                and line["text"].startswith("claude --bg · ~/") and "…" in line["text"]
                and line["text"].endswith(" · edits in place")):
            wrong.append(("command line", line))
    assert wrong == [], (scene, wrong)
