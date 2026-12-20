"""H4 (C5 of the look's second round): file kinds in colour (a designer, 9 December: «put the color on them, based on the haides
palette of course»), in headless Chrome on the fake app with the scene `kinds`: the guide attached, five folders open,
the Diff tab, its first file open beside. No session is started.

In each of the four shipped palettes, every file's kind icon in the Files tree, the Diff tab's list and heads, and the
file pane's head is drawn in its kind's role (code `blue`, data `yellow`, image `purple`, table `green`, pdf `red`,
text and other `text`, archive and binary `dim`), at 3:1 or more on `ground` and on `raised`, and never in `orange` (a
state) or `accent` (the selection). The file pane's head draws the open file's kind (H-1), not a plain file.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_kind_colours.py [--shots DIR]
"""
import asyncio                                                               # pauses
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from ade.model.palette import contrast                                       # the WCAG ratio
from tests.e2e.look_a_page import guide_in_list                              # the manager, the guide attached
from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome
from tests.e2e.pane_page import command                                      # a command as a click sends it
from tests.e2e.test_icons import OPEN_DIRS, OPENED                           # the five folders the frame opens
from tests.e2e.test_quiet_colours import ROLE                                # a role variable as the page draws it
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
PALETTES = ("haides", "haides-light", "dark", "light")                       # the four shipped
KIND_OF = {"file-code": "code", "file-text": "text", "file-type": "pdf", "file-image": "image", "file-braces": "data",
           "file-spreadsheet": "table", "file-archive": "archive", "file-digit": "binary", "file": "other"}  # glyph → kind
ROLE_OF = {"code": "blue", "data": "yellow", "image": "purple", "table": "green", "pdf": "red", "text": "text",
           "other": "text", "archive": "dim", "binary": "dim"}               # C5's table
ROLES = ("blue", "yellow", "purple", "green", "red", "text", "dim", "orange", "accent", "ground", "raised")
DRAWN = r"""(() => { const one = (s) => [s.dataset.icon, getComputedStyle(s).color];
  return {tree: [...document.querySelectorAll('#files .tree-line:not(.dir):not(.cut) > svg.file-icon')].map(one),
    list: [...document.querySelectorAll('.diff-entry > svg.file-icon')].map(one),
    heads: [...document.querySelectorAll('.diff-head svg.file-icon')].map(one),
    pane: [...document.querySelectorAll('#filepane .file-head > svg')].map(one)}; })()"""  # each kind icon, coloured


def hexed(rgb: str) -> str:
    """`rgb(r, g, b)` as `#rrggbb`."""
    return "#%02x%02x%02x" % tuple(int(v) for v in rgb[rgb.index("(") + 1:rgb.index(")")].split(",")[:3])


async def coloured(person, _app) -> dict:
    """Every kind drawn in each palette, with the palette's roles."""
    page, seen = person.page, {}                                             # page 1; per palette
    await guide_in_list(person)                                              # the guide attached
    await until(page, "window.__ade.state().panels.files && window.__ade.state().panels.files.listings['']", 20)
    for _ in range(2):                                                       # each open folder lists once
        await page.eval(f"{OPEN_DIRS}({json.dumps(list(OPENED))})"); await asyncio.sleep(1.2)
    await command(page, "tab", {"tab": "diff"}); await until(page, "document.querySelectorAll('.diff-file').length > 3", 15)
    path = await until(page, "(d => d && d.first.length && d.first[0].path)(window.__ade.state().panels.diff)")
    await command(page, "open-file", {"path": path}); await until(page, "!document.getElementById('filepane').hidden")
    for name in PALETTES:                                                    # each shipped palette
        await command(page, "palette", {"name": name})
        await until(page, f"window.__ade.state().settings.values.palette === {name!r}"); await asyncio.sleep(0.8)
        roles = {role: await page.eval(f"{ROLE}({role!r})") for role in ROLES}  # as the page draws them
        seen[name] = {"roles": roles, "path": path, **await page.eval(DRAWN)}
        await person.shot(f"kind-colours-{name}")
    await command(page, "palette", {"name": "haides"})                      # as it was
    return seen                                                              # for the assertions


def test_each_kind_takes_its_role_in_every_palette(tmp_path, request):
    """H4: every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("kinds",), coloured)                 # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    for name in PALETTES:                                                    # each palette
        got, roles = seen[name], seen[name]["roles"]                         # what was drawn; its roles
        # Catches: the file pane's head drawing a plain file whatever is open (it draws the open file's kind).
        assert [glyph for glyph, _c in got["pane"]] == ["file-text"], (name, got["pane"], got["path"])
        drawn = got["tree"] + got["list"] + got["heads"] + got["pane"]       # every kind icon
        assert len(got["tree"]) > 10 and len(got["list"]) > 10 and got["heads"], name  # each place drawn
        assert {KIND_OF[glyph] for glyph, _c in drawn} == set(ROLE_OF), name  # every kind shown
        for glyph, colour in drawn:                                          # each icon
            role = ROLE_OF[KIND_OF[glyph]]                                   # its kind's role
            # Catches: a kind left in the one grey, coloured from another role, or by a fixed colour that ignores the
            # palette (an id selector of the tree winning over the kind's rule).
            assert colour == roles[role], (name, glyph, colour, role, roles[role])
            # Catches: a state colour or the selection's teal taken for a kind (they keep their meaning).
            assert colour not in (roles["orange"], roles["accent"]), (name, glyph, colour)
            on = [round(contrast(hexed(colour), hexed(roles[g])), 2) for g in ("ground", "raised")]  # its ratios
            # Catches: a kind unreadable on the ground or on the open row's band.
            assert min(on) >= 3.0, (name, glyph, on)
