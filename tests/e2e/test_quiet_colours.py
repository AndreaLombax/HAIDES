"""The quiet colours and the setting «Coloured labels» («colour says one
thing», chosen on pictures, and «a checkbox in the setting to activate the colours as they are today just as a
cosmetic»). On the fake app with the scene `whole` (the guide: two subagents in its strip; no layer installed)
in headless Chrome, at two conditions (the page's defaults at 1440×900; dark, Hack Nerd Font Mono
12 px, zoom 90 and round corners at 1920×1080), read with `getComputedStyle`: at `quiet` (a first start) the labels
are bold words in the text colour with no fill, «n need you» orange in the normal weight, the pane has no outline and
a 1 px line under the line over the session, in the accent while the terminal has the keys (read there), the selected
row is the raised ground with a 2 px marker in the accent and its aura, its name bold, the strip's shown entry bold with
no fill (a layer's own parts are its own checks');
at `coloured` each is drawn in colour, on the Session tab (purple) and on the Diff tab (blue). The
settings panel's row `Coloured labels` shows the chosen value; a press changes it; a reload keeps it. No session is
started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_quiet_colours.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command                                      # a command as a click sends it
from tests.e2e.test_settings import click                                    # a real click
from tests.e2e.settings_page import unfold                                   # a folding row opened
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
GUIDE = "0000000d"                                                           # «write the api guide»: its strip
PERSON = [("palette", {"name": "dark"}), ("font", {"family": "Hack Nerd Font Mono"}), ("size", {"px": 12}),
          ("zoom", {"percent": 90}), ("corners", {"value": "round"})]       # the settings in use
DRAWN = """(() => { const css = (s) => (e => e && getComputedStyle(e))(document.querySelector(s));
  const one = (s) => { const c = css(s); return c && {bg: c.backgroundColor, fg: c.color, weight: c.fontWeight,
    pad: c.paddingLeft, shadow: c.boxShadow}; };
  const pane = css('#pane'), tabs = css('#tabs'), strip = css('#strip');  // (no border: its colour is the text's)
  return {label: one('.label-sessions'), files: one('.label-files'), need: one('.label-need'),
    pane: [pane.borderTopWidth, pane.borderTopColor], under: [tabs.borderBottomWidth, tabs.borderBottomColor],
    strip: [strip.borderTopWidth, strip.borderTopColor], word: one('.tab.shown .tab-text'),
    row: one('#sessions .row.selected'), name: one('#sessions .row.selected .name'),
    second: one('#sessions .row.selected .line + .line'), dot: one('#sessions .row.selected .dot'),
    entry: one('#strip .entry.on'), tab: document.getElementById('pane').dataset.tab}; })()"""


ROLE = ("((name) => { const d = document.createElement('div'); d.style.color = `var(--${name})`; document.body.append(d); "
        "const c = getComputedStyle(d).color; d.remove(); return c; })")     # a role variable as the page draws it
ROW = ("(() => { const r = [...document.querySelectorAll('.settings-line')].find((l) => "
       "l.querySelector('.settings-word').innerText === 'Coloured labels'); return r && "
       "[...r.querySelectorAll('.settings-btn')].map((b) => b.innerText + (b.classList.contains('chosen') ? '*' : '')); })()")
ON = ("(() => { const r = [...document.querySelectorAll('.settings-line')].find((l) => "
      "l.querySelector('.settings-word').innerText === 'Coloured labels'); const b = [...r.querySelectorAll('.settings-btn')]"
      ".find((e) => e.innerText === 'on').getBoundingClientRect(); return [b.left + b.width / 2, b.top + b.height / 2]; })()")


async def roles(page) -> dict:
    """The role variables the palette set, as computed colours (the raised ground included)."""
    names = ("ground", "raised", "text", "dim", "line", "purple", "blue", "green", "orange", "accent")  # the roles read here
    return {name: await page.eval(f"{ROLE}({name!r})") for name in names}   # rgb(...) each


async def drawn(page, tab: str) -> dict:
    """The parts as drawn, once the tab is `tab` and the strip drew."""
    return await until(page, f"(d => d.tab === {tab!r} && d.entry && d)({DRAWN})", 15.0)  # every part drawn


async def both_looks(person, seen: dict, condition: str) -> None:
    """At `quiet`, then at `coloured` on each tab, then back to `quiet`."""
    page = person.page                                                       # the page
    await until(page, "(document.dispatchEvent(new CustomEvent('ade:focus', {detail: 'terminal'})), !!document.activeElement && !!document.activeElement.closest('#term'))", 15)  # the keys in the terminal, at both conditions
    seen[f"{condition}/quiet"] = await drawn(page, "session")                # the default
    await command(page, "colours", {"value": "coloured"})                    # the coloured labels
    await until(page, "window.__ade.state().settings.values.colours === 'coloured'")  # pushed
    seen[f"{condition}/coloured"] = await drawn(page, "session")             # on the Session tab
    await command(page, "tab", {"tab": "diff"})                              # the Diff tab
    seen[f"{condition}/coloured-diff"] = await until(page, f"(d => d.tab === 'diff' && d)({DRAWN})")
    await command(page, "tab", {"tab": "session"})                           # back
    await command(page, "colours", {"value": "quiet"})                       # quiet again
    await until(page, "window.__ade.state().settings.values.colours === 'quiet'")


async def checks(person, _app) -> dict:
    """Both looks at both conditions; then the settings panel's row, a press, a reload."""
    page, seen = person.page, {}                                             # the page; what was found
    await unfolded(person, GUIDE)                                            # 1440×900, the guide selected
    seen["roles-1440"] = await roles(page)                                   # the built-in palette's roles
    await both_looks(person, seen, "1440")                                   # the page's defaults
    for name, args in PERSON:                                                # the settings in use
        await command(page, name, args)                                      # as the panel sends them
    await page.viewport(1920, 1080)                                          # the person's window
    await until(page, "Math.abs(parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--zoom')) - 0.9) < 0.001")
    seen["roles-1920"] = await roles(page)                                   # dark's roles
    await both_looks(person, seen, "1920")                                   # the settings in use
    await click(person, ".menu-settings")                                    # the settings panel
    await unfold(person, "More")                                             # the row is inside «More»
    seen["row"] = await until(page, ROW)                                     # the row, the chosen value marked
    seen["words"] = await page.eval("[...document.querySelectorAll('.settings-line .settings-word')].map((w) => w.innerText)")
    x, y = await page.eval(ON)                                               # its `on`
    await (await person.front()).mouse(x, y)                                 # pressed
    seen["pressed"] = await until(page, "window.__ade.state().settings.values.colours === 'coloured' && "
                                        f"(r => r.includes('on*') && r)({ROW})")  # pushed, the row follows
    again = await person.chrome.new_page(await page.eval("location.href"), 1440, 900)  # a reload
    assert await person.wait_ready(page=again)                               # booted
    seen["reloaded"] = await until(again, "(v => v === 'coloured' && v)(document.documentElement.dataset.colours)")
    await person.chrome.close_page(again)                                    # gone
    return seen                                                              # for the assertions


def expected(role: dict, look: str, line: str, big: bool) -> dict:
    """The values of `look` (`quiet` or `coloured`), `line` the pane's colour on the tab shown; `big` the
    settings in use (zoom 90: `--s10` is 9 px). Written out here, never read from the page."""
    s10, clear = "9px" if big else "10px", "rgba(0, 0, 0, 0)"                # the measure; no fill
    if look == "quiet":                                                      # colour says one thing
        return {"label": [clear, role["text"], "700", "0px"], "files": [clear, role["text"], "700"],
                "need": [clear, role["orange"], "400"], "pane": ["0px", role["text"]], "under": ["1px", role["accent"]],
                "word": [role["text"], "700"], "row": [role["raised"], (  # the accent's marker, then its aura, as computed
                    "rgb(102, 217, 239) 2px 0px 0px 0px inset, color(srgb 0.4 0.85098 0.937255 / 0.6) 3px 0px 4px -1px inset"
                    if big else "rgb(16, 184, 184) 2px 0px 0px 0px inset, color(srgb 0.0627451 0.721569 0.721569 / 0.6) "
                    "3px 0px 4px -1px inset")],
                "name": [role["text"], "700"], "second": role["dim"], "dot": role["accent"],
                "entry": [clear, role["text"], "700"]}
    return {"label": [role["purple"], role["ground"], "700", s10], "files": [role["blue"], role["ground"], "400"],
            "need": [role["orange"], role["ground"], "400"], "pane": ["2px", role[line]], "under": ["1px", role[line]],
            "word": [role[line], "700"], "row": [role["text"], "none"], "name": [role["ground"], "400"],
            "second": role["ground"], "dot": role["ground"], "entry": [role["text"], role["ground"], "400"]}


def taken(d: dict) -> dict:
    """The drawn parts in the shape of `expected`."""
    one = lambda e, *keys: [e[k] for k in keys]                              # some values of one part
    return {"label": one(d["label"], "bg", "fg", "weight", "pad"), "files": one(d["files"], "bg", "fg", "weight"),
            "need": one(d["need"], "bg", "fg", "weight"), "pane": d["pane"], "under": d["under"],
            "word": one(d["word"], "fg", "weight"), "row": one(d["row"], "bg", "shadow"),
            "name": one(d["name"], "fg", "weight"), "second": d["second"]["fg"], "dot": d["dot"]["fg"],
            "entry": one(d["entry"], "bg", "fg", "weight")}


def test_the_quiet_colours_by_default_and_the_first_look_with_the_setting(tmp_path, request):
    """At both conditions: quiet by default, the coloured labels at `coloured` on both tabs; the
    settings panel's row, a press on it, a reload."""
    seen = run_pair(tmp_path, request, ("whole",), checks)                   # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    for condition, big in (("1440", False), ("1920", True)):                # the two conditions
        role = seen[f"roles-{condition}"]                                    # that palette's roles
        # Catches: a label still filled, «n need you» bold, an outline, a coloured line under the tabs, the inverse
        # row, a filled strip entry at a first start (the person chose the quiet look).
        assert taken(seen[f"{condition}/quiet"]) == expected(role, "quiet", "line", big), condition
        # Catches: «Coloured labels» on that draws less (or other) than its colours, on either tab.
        assert taken(seen[f"{condition}/coloured"]) == expected(role, "coloured", "purple", big), condition
        diff = taken(seen[f"{condition}/coloured-diff"])                     # the Diff tab
        assert (diff["pane"], diff["under"], diff["word"]) == (["2px", role["blue"]], ["1px", role["blue"]],
                                                               [role["blue"], "700"]), condition
        # Guards: the strip's line, `line` 1 px in both looks.
        assert seen[f"{condition}/quiet"]["strip"] == seen[f"{condition}/coloured"]["strip"] == ["1px", role["line"]]
    # Catches: no row for the setting, a row elsewhere than after Corners, a press that changes nothing, a choice lost
    # at a reload.
    assert seen["row"] == ["off*", "on"] and seen["words"][seen["words"].index("Corners") + 1] == "Coloured labels"
    assert seen["pressed"] == ["off", "on*"] and seen["reloaded"] == "coloured"
