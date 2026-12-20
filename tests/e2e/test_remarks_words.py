"""The words and the shown tab, on the fake app with the scene `whole` in headless
Chrome. The settings panel, with the import open, names no product (`VS Code`, `GNOME`) and no «Outside keys»; the keys
switch's row reads «Remote typing» with a dim line saying what it does and when it ends; its mark in the tab row says
`remote typing`. The shown tab: its word in the pane's line colour and bold, no bar, the pane's
outline 2 px, on Session and on Diff. No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_remarks_words.py [--shots DIR]
"""
import asyncio                                                               # a pause after a scroll
import re                                                                    # a clock time in the row

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.settings_page import into_view, unfold                       # folding rows; a row in view
from tests.e2e.test_settings import click                                    # a real click
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
COMMAND = ("fetch('command', {{method: 'POST', headers: {{'Content-Type': 'application/json'}}, "
           "body: JSON.stringify({{name: {!r}, args: {}}})}}).then((r) => r.json())")  # what a click would send
ROW = ("(() => { const r = [...document.querySelectorAll('.settings-line')].find((l) => "
       "l.innerText.startsWith('Remote typing')); return r && r.innerText.replace(/\\s+/g, ' '); })()")  # the switch
TAB = ("(() => { const t = document.querySelector('.tab.shown .tab-text'), p = document.getElementById('pane'); "
       "const probe = document.createElement('div'); probe.style.color = 'var(--pane-line)'; p.append(probe); "
       "const line = getComputedStyle(probe).color; probe.remove(); const cs = getComputedStyle(t); "
       "return {color: cs.color, line, weight: cs.fontWeight, border: getComputedStyle(p).borderTopWidth, "
       "bar: getComputedStyle(t.parentElement).boxShadow, text: t.innerText}; })()")  # the shown tab, as drawn


async def settings_words(person, seen: dict) -> None:
    """The settings panel with the import open: its words, the switch's row and line, the mark once on."""
    page = person.page                                                       # the page
    await click(person, ".menu-settings")                                    # the key menu's button
    await until(page, "document.querySelectorAll('.settings-themes .settings-row').length === 4")  # the palettes
    await unfold(person, "Theme", "More")                                    # the palettes; the import, the switch
    await into_view(page, ".settings-import")                                # in the panel's view
    await click(person, ".settings-import")                                  # `+ import a palette…`
    seen["imports"] = await until(page, "(() => { const t = document.querySelector('.settings-imports').innerText; "
                                        "return t.includes('Profile 1') && t; })()")  # the profiles came
    seen["panel"] = await page.eval("document.getElementById('panel').innerText")  # every word of the panel
    seen["hints"] = await page.eval("[...document.querySelectorAll('.settings-imports .settings-btn')]"
                                    ".map((b) => [b.innerText, b.title])")   # the two buttons and their hints
    seen["note-dark"] = await page.eval("[...document.querySelectorAll('.settings-themes .settings-row')].find((r) => "
                                        "r.querySelector('.settings-name').innerText === 'Dark').querySelector('.settings-sub').innerText")
    seen["row"] = await until(page, ROW)                                     # the switch's row
    seen["line"] = await page.eval("document.querySelector('.settings-keys-note').innerText")  # the dim line
    seen["line-fg"] = await page.eval("[getComputedStyle(document.querySelector('.settings-keys-note')).color, "
                                      "getComputedStyle(document.querySelector('.settings-word')).color]")  # dim, both
    await person.shot("remarks-words-01-settings")
    await page.eval("([...document.querySelectorAll('.settings-line .settings-btn')].find((b) => b.innerText.trim() "
                    "=== 'switch on').scrollIntoView({block: 'center'}), 1)")  # in view: the panel is taller in
    await asyncio.sleep(0.3)                                                 # boxes; settled
    await click(person, ".settings-line .settings-btn", "switch on")         # the switch on
    seen["row-on"] = await until(page, f"(t => t && t.includes('switch off') && t)({ROW})")  # drawn
    seen["mark"] = await until(page, "document.getElementById('marks').innerText.replace(/\\s+/g, ' ')")
    seen["mark-hint"] = await page.eval("document.querySelector('#marks .mark-keys').title")  # its hint
    await person.key("Escape")                                               # closed
    await until(page, "document.getElementById('panel').hidden")


async def shown_tab(person, seen: dict) -> None:
    """The shown tab, quiet (the default); then with «Coloured labels» on, on Session,
    then on Diff."""
    page = person.page                                                       # the page
    seen["quiet"] = await until(page, TAB)                                   # the default look
    await page.eval(COMMAND.format("colours", '{value: "coloured"}'))       # the coloured labels
    await until(page, "document.documentElement.dataset.colours === 'coloured'")
    seen["session"] = await until(page, TAB)                                 # Session shown
    await page.eval(COMMAND.format("tab", '{tab: "diff"}'))                  # the Diff tab
    seen["diff"] = await until(page, f"(s => s.text.startsWith('Diff') && s)({TAB})")  # drawn
    await person.shot("remarks-words-02-diff-tab")
    seen["blue"] = await page.eval("(() => { const d = document.createElement('div'); d.style.color = 'var(--blue)'; "
                                   "document.body.append(d); const c = getComputedStyle(d).color; d.remove(); return c; })()")
    seen["purple"] = await page.eval("(() => { const d = document.createElement('div'); d.style.color = 'var(--purple)'; "
                                     "document.body.append(d); const c = getComputedStyle(d).color; d.remove(); return c; })()")
    seen["text"] = await page.eval("(() => { const d = document.createElement('div'); d.style.color = 'var(--text)'; "
                                   "document.body.append(d); const c = getComputedStyle(d).color; d.remove(); return c; })()")
    await page.eval(COMMAND.format("tab", '{tab: "session"}'))               # back
    await page.eval(COMMAND.format("colours", '{value: "quiet"}'))          # as it was


async def words_checks(person, app) -> dict:
    """The checks in the order a person meets them."""
    seen = {}                                                                # what was found
    await unfolded(person, "0000000d")                                       # the guide's row: a Diff tab
    await settings_words(person, seen)                                       # the settings' words
    await shown_tab(person, seen)                                            # the shown tab
    return seen                                                              # for the assertions


def test_no_product_names_remote_typing_and_the_shown_tab(tmp_path, request):
    """No product names, «Remote typing», the shown tab, on the page."""
    seen = run_pair(tmp_path, request, ("whole",), words_checks)             # one run
    # Catches: a product's name on screen (`VS Code`, `GNOME`), or the switch's other label.
    for word in ("VS Code", "GNOME", "Outside keys"):                        # none of them
        assert word not in seen["panel"], word
    assert seen["imports"].startswith("From your terminal's colour profiles, one click each: Profile 1")
    assert "Or a file: a palette, or an editor's colour theme (JSON)." in seen["imports"]
    assert seen["hints"] == [["palette file", "a palette in this app's own format"],
                             ["theme file", "a colour theme in JSON with a `colors` section; comments allowed"]]
    assert seen["note-dark"] == "Monokai"                                    # the built-in's note
    # Catches: a row whose label does not say what it does.
    assert seen["row"] == "Remote typing off switch on"
    assert seen["line"] == "lets another Claude session type into the selected one · switches itself off after 60 min"
    assert seen["line-fg"][0] == seen["line-fg"][1]                          # dim, as the row's word
    assert re.fullmatch(r"Remote typing on until \d\d:\d\d switch off", seen["row-on"])
    assert re.fullmatch(r"remote typing on until \d\d:\d\d", seen["mark"])   # the mark's word
    assert seen["mark-hint"] == "Other sessions may type into this session until then; switched off in the settings"
    # Catches: the shown tab in a colour, or an outline, in the quiet look (colour says one thing).
    assert (seen["quiet"]["color"], seen["quiet"]["weight"], seen["quiet"]["border"]) == (seen["text"], "700", "0px")
    # Catches (with «Coloured labels» on): the shown tab told apart by the outline's colour alone.
    for tab, role in (("session", "purple"), ("diff", "blue")):              # each tab, its role
        shown = seen[tab]                                                    # as drawn
        assert shown["color"] == shown["line"] == seen[role], (tab, shown)   # the word in the pane's line colour
        assert shown["weight"] == "700" and shown["border"] == "2px", (tab, shown)  # bold; a 2 px outline
        assert shown["bar"] == "none", (tab, shown)                          # no bar
