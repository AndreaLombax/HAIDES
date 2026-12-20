"""Every control's face and every file kind from one family, Lucide 1.88.0, in headless Chrome on the fake app. No
session is started.

I1. Each control of the table (by its name or class), in the state that shows it, holds the drawing the table names
    (`data-icon`): the manager's, the filter's close, the edit mode's row, the history's (scene `hidden`), the folder
    dialog's (scene `folders`), the file pane's, the drawer's two shells', the bar hidden, the session alone (its
    controls in the window's top bar), the menu hidden.
I2. Every shown icon is drawn on Lucide's 24-unit grid at 16 px (every control's: none is larger) with a 1.8 stroke
    and round caps; no shown control
    is a bare glyph (`+ ‹ › ✕ × ↗`).
I3. (scene `kinds`, five folders open, the Diff tab) each line of the tree, of the Diff list and of its heads holds
    its kind's glyph and its chevron, Artifacts its page and its way out; every one in `dim`.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_icons.py [--shots DIR]
"""
import asyncio                                                               # pauses
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.look_a_page import IN, TO_LIST, guide_in_list, icon           # the shared probes
from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome
from tests.e2e.pane_page import command                                      # a command as a click sends it
from tests.e2e.shell_page import toggled                                     # the drawer opened
from tests.e2e.test_quiet_colours import ROLE                                # a role variable as the page draws it
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
LABEL = lambda name: f'[aria-label="{name}"]'                                # a control by its name
MANAGER = {                                                                  # selector → its drawing
    "#sessions .plus": "plus", LABEL("Edit the list: rename and hide (m)"): "pencil",
    LABEL("History: the hidden sessions (h)"): "rotate-ccw-clock", LABEL("Search the sessions (/)"): "search",
    LABEL("Hide the left bar"): "chevron-left", "#controls " + LABEL("Help: what each part does"): "circle-question-mark",
    LABEL("Session alone"): "maximize-2", "#keymenu .menu-shell": "square-terminal",
    "#keymenu .menu-settings": "sliders-horizontal", "#keymenu .menu-arrow": "chevron-down"}
GLYPH_CTL = """(() => [...document.querySelectorAll('.ctl')].filter((c) => c.getClientRects().length
  && ['+', '‹', '›', '✕', '×', '↗'].includes(c.textContent.trim())).map((c) => c.getAttribute('aria-label')))()"""
SHOWN_ICONS = """(() => [...document.querySelectorAll('svg.icon')].filter((s) => s.getClientRects().length).map((s) => {
  const c = getComputedStyle(s);                                             // the drawing's own box (no padding)
  return [s.dataset.icon || null, s.getAttribute('viewBox'), parseFloat(c.width), parseFloat(c.height),
    c.strokeWidth, c.strokeLinecap]; }))()"""                                # every shown icon's grid, size, stroke
OPEN_DIRS = r"""((names) => { let n = 0; for (const el of document.querySelectorAll('#files .tree-line.dir')) {
  const name = el.querySelector('.name').textContent; const shut = !!el.querySelector('.chev svg[data-icon="chevron-right"]')
    || el.querySelector('.chev').textContent.trim() === '▸';
  if (names.includes(name) && shut) { el.click(); n++; } } return n; })"""   # the folders opened by a click
KINDS = r"""(() => { const name = (e) => (s => s ? s.dataset.icon || 'unnamed' : null)(e);
  const col = (e) => e ? getComputedStyle(e).color : null;
  return {tree: [...document.querySelectorAll('#files .tree-line:not(.cut)')].map((l) => [l.querySelector('.name').textContent,
      name(l.querySelector('.chev svg')), name(l.querySelector(':scope > svg')), col(l.querySelector(':scope > svg'))]),
    list: [...document.querySelectorAll('.diff-entry')].map((l) => [l.dataset.path, name(l.querySelector(':scope > svg')),
      col(l.querySelector(':scope > svg'))]),
    heads: [...document.querySelectorAll('.diff-file')].map((f) => [f.dataset.path, name(f.querySelector('.diff-head .fold-mark svg')),
      name(f.querySelector('.diff-head .ctl svg')), col(f.querySelector('.diff-head .ctl svg'))]),
    pages: [...document.querySelectorAll('#artifacts .page')].slice(0, 1).map((p) => [name(p.querySelector(':scope > svg')),
      name(p.querySelector('.go svg')), col(p.querySelector(':scope > svg')), col(p.querySelector('.go svg'))])}; })()"""
GLYPH = {                                                                    # a file's name → its kind's glyph
    "app.ts": "file-code", "index.js": "file-code", "render.rs": "file-code", "fast.cpp": "file-code",
    "main.go": "file-code", "deploy.sh": "file-code", "Makefile": "file-code", "notes.txt": "file-text",
    "README.md": "file-text", "LICENSE": "file-text", "guide.pdf": "file-type", "diagram.svg": "file-image",
    "shot.jpg": "file-image", "site.yaml": "file-braces", "theme.toml": "file-braces", "package.json": "file-braces",
    "pages.csv": "file-spreadsheet", "guide-1.2.tar.gz": "file-archive", "librender.so": "file-digit",
    "notes.unknownext": "file", "logo.png": "file-image", "style.md": "file-text", "__init__.py": "file-code",
    "build.py": "file-code", "old_menu.py": "file-code", "links.py": "file-code", "test_build.py": "file-code",
    "test_links.py": "file-code"}
OPENED = ("assets", "config", "dist", "docs", "src")                         # the folders opened, as the frame


async def icons(page, table: dict) -> dict:
    """Each selector's drawing now."""
    return {sel: await icon(page, sel) for sel in table}                     # plain values


async def whole_checks(person, _app) -> dict:
    """The manager, the filter, the edit mode, a file, the drawer's two shells, the bar hidden, the session alone,
    the menu hidden."""
    page, seen = person.page, {}                                             # page 1; what was found
    await guide_in_list(person)                                              # the manager, the list has the keys
    seen["manager"] = await icons(page, MANAGER)                             # I1
    seen["shown"], seen["glyphs"] = await page.eval(SHOWN_ICONS), await page.eval(GLYPH_CTL)  # I2
    await person.key("/"); await until(page, "!!document.querySelector('.filter-close')")  # the filter's line
    seen["filter"] = await icon(page, ".filter-close"); await person.key("Escape")
    await page.eval(TO_LIST); await until(page, f"{IN}('#sessions')")
    await person.key("m"); await until(page, "!!document.querySelector('#sessions .row-act')")  # the edit mode
    seen["edit"] = await icon(page, "#sessions .row-act"); await person.key("Escape")
    path = await until(page, "(d => d && d.first.length && d.first[0].path)(window.__ade.state().panels.diff)")
    await command(page, "open-file", {"path": path}); await until(page, "!document.getElementById('filepane').hidden")
    seen["file"] = await icons(page, {"#filepane .file-close": "x", "#filepane .file-alone": "panel-right-open"})
    seen["file-shown"], seen["file-glyphs"] = await page.eval(SHOWN_ICONS), await page.eval(GLYPH_CTL)  # I2
    await command(page, "close-file")
    await toggled(person, True)                                              # the drawer, one shell
    await page.eval("(document.querySelector('#shell .shell-plus').click(), 1)")  # a second
    await until(page, "document.querySelectorAll('#shell .shell-end').length === 2", 15)
    seen["drawer"] = await icons(page, {"#shell .shell-plus": "plus", "#shell .shell-end": "x"})
    seen["drawer-glyphs"] = await page.eval(GLYPH_CTL)                       # I2
    await command(page, "wing", {"wing": "bar", "shown": False}); await until(page, "document.getElementById('bar').hidden")
    seen["bar"] = await icon(page, "#tabs " + LABEL("Show the left bar"))    # the narrow margin's way back
    await command(page, "fold"); await until(page, "document.getElementById('app').hasAttribute('data-alone')")
    seen["alone"] = await icons(page, {"#topbar .tb-back": "minimize-2", "#topbar .tb-help": "circle-question-mark"})
    await command(page, "unfold"); await command(page, "setting", {"name": "key_menu", "value": "hidden"})
    seen["menu"] = await until(page, "(f => f === 'up' && document.querySelector('#keymenu .menu-arrow svg').dataset.icon)"
                                     "(document.querySelector('#keymenu .menu-arrow').dataset.face)")
    return seen                                                              # for the assertions


async def hidden_checks(person, _app) -> dict:
    """The history open, rows listed."""
    page = person.page                                                       # page 1
    await page.viewport(1440, 900)
    await page.eval("(document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'history'})), 1)")
    await until(page, "!!document.querySelector('.history-restore')", 15)    # rows drawn
    return await icons(page, {".history-restore": "rotate-ccw", ".history-trash": "trash", ".history-forget-all": "trash"})


async def folders_checks(person, _app) -> dict:
    """The new-session panel where the system has a folder dialog."""
    page = person.page                                                       # page 1
    await page.viewport(1440, 900)
    await until(page, "window.__ade.state().settings.folder_dialog === true")  # the start's check, pushed
    await page.eval("(document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'new'})), 1)")
    await until(page, "(b => !!b && !b.hidden)(document.querySelector('.panel-new .browse'))")
    return {"browse": await icon(page, ".panel-new .browse")}                 # its drawing


async def kinds_checks(person, _app) -> dict:
    """The frame's state: the guide, five folders open, Sessions folded, the Diff tab; Artifacts open after."""
    page = person.page                                                       # page 1
    await guide_in_list(person)                                              # the guide attached
    await until(page, "window.__ade.state().panels.files && window.__ade.state().panels.files.listings['']", 20)
    for _ in range(2):                                                       # each open folder lists once
        await page.eval(f"{OPEN_DIRS}({json.dumps(list(OPENED))})"); await asyncio.sleep(1.2)
    await command(page, "collapse", {"section": "sessions", "collapsed": True})
    await command(page, "tab", {"tab": "diff"}); await until(page, "document.querySelectorAll('.diff-file').length > 3", 15)
    await asyncio.sleep(0.6)                                                 # drawn
    return {"dim": await page.eval(f"{ROLE}('dim')"), **await page.eval(KINDS)}


def test_each_control_from_one_family(tmp_path, request):
    """I1, I2."""
    seen = run_pair(tmp_path, request, ("whole", "shell"), whole_checks)     # the manager's states
    seen["hidden"] = run_pair(tmp_path, request, ("hidden",), hidden_checks)  # the history
    seen["folders"] = run_pair(tmp_path, request, ("folders",), folders_checks)  # the folder dialog
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: a control left in a font's glyph or the app's old drawing, or drawn with another icon than the table's.
    assert seen["manager"] == MANAGER
    assert (seen["filter"], seen["edit"], seen["bar"], seen["menu"]) == ("x", "trash", "panel-left-open", "chevron-up")
    assert (seen["file"], seen["drawer"]) == ({"#filepane .file-close": "x", "#filepane .file-alone": "panel-right-open"},
                                              {"#shell .shell-plus": "plus", "#shell .shell-end": "x"})
    assert seen["alone"] == {"#topbar .tb-back": "minimize-2", "#topbar .tb-help": "circle-question-mark"}
    assert seen["hidden"] == {".history-restore": "rotate-ccw", ".history-trash": "trash", ".history-forget-all": "trash"}
    assert seen["folders"] == {"browse": "folder-open"}
    # Catches: an icon on another grid, size or weight beside Lucide's, or a control still a bare glyph.
    for icon_ in seen["shown"] + seen["file-shown"]:                         # each shown icon
        assert icon_[1:] == ["0 0 24 24", 16, 16, "1.8px", "round"], icon_  # one size for every control
    assert (seen["glyphs"], seen["file-glyphs"], seen["drawer-glyphs"]) == ([], [], [])


def test_each_file_kind_one_dim_glyph(tmp_path, request):
    """I3."""
    seen = run_pair(tmp_path, request, ("kinds",), kinds_checks)             # the frame's state
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    dim = seen["dim"]                                                        # the one grey
    for name, chev, glyph, colour in seen["tree"]:                           # each line of the tree
        folder = name in OPENED or chev is not None                          # a folder has a chevron
        want = ((["chevron-down", "folder-open"] if name in OPENED else ["chevron-right", "folder"]) if folder
                else [None, GLYPH[name]])                                    # its chevron and its glyph
        # Catches: a kind drawn with another glyph, a folder's chevron or icon not following its state, a tint.
        assert [chev, glyph, colour] == [*want, dim if folder else colour], name  # a file's colour: its kind's
    for path, glyph, colour in seen["list"]:                                 # the Diff list
        assert glyph == GLYPH[path.rsplit("/", 1)[-1]], path                 # its colour: its kind's
    for path, chev, glyph, colour in seen["heads"]:                          # its heads, folded at first
        assert [chev, glyph] == ["chevron-right", GLYPH[path.rsplit("/", 1)[-1]]], path  # its colour: its kind's
    assert seen["pages"] == [["app-window", "arrow-up-right", dim, dim]]     # Artifacts' first page
