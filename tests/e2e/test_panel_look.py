"""The chosen value and the pointer in every panel; the settings in their groups (chosen
on pictures), in headless Chrome on the fake app at 1440×900: the settings' heads and boxes (1 px
`line`, the corner, 4 px inside, 4 px under the head, 18 px to the next head, «More» 20 px further down, the lines
11 px in), no rule between the blocks; a chosen row raised with a 2 px `text` marker, its weight unchanged; a chosen button raised with a `text` line,
bold; a row and a button under the pointer raised, nothing else changed, no motion; `↵ start` filled under the
pointer; the same look in the new-session panel (a folder, Model and Effort, the completion list) and on the worktree
list's rows; with «Coloured labels» on, the inverse block. No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_panel_look.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.settings_page import into_view, unfold                       # folding rows; a row in view
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
ROLES = """(() => { const d = document.createElement('div'); document.body.append(d); const out = {};
  for (const r of ['ground', 'raised', 'line', 'text', 'dim']) { d.style.color = `var(--${r})`; out[r] = getComputedStyle(d).color; }
  d.remove(); return out; })()"""                                            # each role's computed colour
LOOK = """((sel, text) => { const e = [...document.querySelectorAll(sel)].find((x) => x.offsetParent && (!text
  || x.innerText.trim().startsWith(text))); if (!e) return null; const c = getComputedStyle(e), r = e.getBoundingClientRect();
  return {bg: c.backgroundColor, fg: c.color, weight: c.fontWeight, shadow: c.boxShadow, border: c.borderTopColor,
          radius: c.borderTopLeftRadius, x: r.left, y: r.top, w: r.width, h: r.height, motion: c.transitionDuration}; })"""
BOXES = """(() => { const p = document.querySelector('.panel-settings'); const kids = [...p.children];
  const box = (b) => { const r = b.getBoundingClientRect(), c = getComputedStyle(b); return {top: r.top, bottom: r.bottom,
    border: c.borderTopWidth + ' ' + c.borderTopColor, radius: c.borderTopLeftRadius, pad: c.paddingTop + ' ' + c.paddingBottom,
    lines: [...b.querySelectorAll(':scope > .settings-line')].map((l) => [l.querySelector('.settings-word').textContent,
      getComputedStyle(l).paddingLeft]), rows: [...b.querySelectorAll('.settings-row')].length}; };
  return {heads: kids.filter((k) => k.classList.contains('field-head')).map((h) => [h.innerText.replace(/\\s+/g, ' ').trim(),
            h.getBoundingClientRect().bottom, h.getBoundingClientRect().top]),
          boxes: kids.filter((k) => k.classList.contains('settings-box')).map(box),
          rules: kids.filter((k) => k.classList.contains('rule')).map((k) => k.className)}; })()"""
CENTRE = """((sel, text) => { const e = [...document.querySelectorAll(sel)].find((x) => x.offsetParent && (!text
  || x.innerText.trim().startsWith(text))); if (!e) return null; const r = e.getBoundingClientRect();
  return [r.left + r.width / 2, r.top + r.height / 2]; })"""


async def look(page, sel: str, text: str = "") -> dict:
    """An element's computed look and box."""
    return await page.eval(f"{LOOK}({json.dumps(sel)}, {json.dumps(text)})")  # as drawn


async def hover(page, sel: str, text: str = "") -> dict:
    """The pointer moved onto the element; its look then."""
    at = await page.eval(f"{CENTRE}({json.dumps(sel)}, {json.dumps(text)})")  # its middle
    if not at:                                                               # not drawn
        return None                                                          # said as nothing
    x, y = at                                                                # where the pointer goes
    await page.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y})  # the browser's own move
    await settle(0.3)                                                        # drawn
    return await look(page, sel, text)                                       # under the pointer


async def away(page) -> None:
    """The pointer moved to an empty place of the panel's column."""
    await page.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": 700, "y": 880}); await settle(0.2)


async def settings(person) -> dict:
    """The settings panel: its boxes, a chosen row and button, a row and a button under the pointer."""
    page, seen = person.page, {}                                             # the page; per case
    await page.eval("(document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'settings'})), 1)")
    await until(page, "document.querySelectorAll('.settings-themes .settings-row').length === 4 && "
                      "document.querySelectorAll('.settings-fonts .settings-row').length > 1", 10.0)
    await away(page)
    seen["boxes"] = await page.eval(BOXES)                                   # heads, boxes, rules (every row closed)
    await unfold(person, "Theme", "More")                                    # the palettes; Corners
    await away(page)
    seen["row"] = await look(page, ".settings-themes .settings-row.chosen")  # Haides, chosen at a first start
    seen["plain_row"] = await look(page, ".settings-themes .settings-row", "Dark")
    seen["row_over"] = await hover(page, ".settings-themes .settings-row", "Light")  # under the pointer
    await into_view(page, ".settings-box-more .settings-btn", "round")       # Corners in the panel's view
    await away(page)
    seen["button"] = await look(page, ".settings-box-more .settings-btn.chosen", "square")  # square: the default
    seen["plain_button"] = await look(page, ".settings-box-more .settings-btn", "round")
    seen["button_over"] = await hover(page, ".settings-box-more .settings-btn", "round")
    seen["chosen_over"] = await hover(page, ".settings-box-more .settings-btn", "square")
    await person.shot("panel-look-settings")
    await away(page)
    await command(page, "colours", {"value": "coloured"}); await settle(0.6)  # «Coloured labels» on
    seen["coloured"] = [await look(page, ".settings-themes .settings-row.chosen"),
                        await look(page, ".settings-box-more .settings-btn.chosen", "on")]
    await command(page, "colours", {"value": "quiet"}); await settle(0.4)    # back
    await person.key("Escape"); await settle(0.3)                            # closed
    return seen


async def new_panel(person) -> dict:
    """The new-session panel: the chosen folder, a pressed value of Model, `↵ start` under the pointer, the list Tab
    walks."""
    page, seen = person.page, {}                                             # the page; per case
    await page.eval("(document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'new'})), 1)")
    await until(page, "document.querySelectorAll('#panel .folders .folder').length > 1", 10.0)
    await away(page)
    seen["folder"] = await look(page, "#panel .folders .folder.chosen")      # the selected session's folder
    seen["count"] = await look(page, "#panel .folders .folder.chosen .count")
    await page.eval("document.querySelector('#panel .choice-fold').click()"); await settle(0.2)  # its two rows
    await page.eval("[...document.querySelectorAll('#panel .choice-btn')].find((b) => b.textContent === 'opus').click()")
    await settle(0.3); await away(page)
    seen["choice"] = await look(page, "#panel .choice-btn.chosen")           # pressed
    seen["folder_over"] = await hover(page, "#panel .folders .folder:not(.chosen)")
    seen["start_over"] = await hover(page, "#panel .act.start")              # filled under the pointer
    await away(page)
    await page.eval("document.querySelector('#panel .other-folder').focus()"); await settle(0.2)
    await person.key("Tab"); await settle(0.8); await person.key("Tab"); await settle(0.8)  # opens, then walks
    seen["name"] = await look(page, ".folder-list .folder-name.on")          # the highlighted name
    await person.shot("panel-look-new")
    await person.key("Escape"); await settle(0.2); await person.key("Escape"); await settle(0.3)
    return seen


async def checks(person, _app) -> dict:
    """The settings panel, then the new-session panel, at 1440×900."""
    await unfolded(person)                                                   # the manager
    seen = {"roles": await person.page.eval(ROLES)}                          # each role's colour
    seen["settings"] = await settings(person)
    seen["new"] = await new_panel(person)
    return seen


def raised_row(e: dict, role: dict) -> bool:
    """The chosen row's look: raised, the 2 px marker in `text`, its words in `text`, the normal weight."""
    return (e["bg"], e["fg"], e["weight"]) == (role["raised"], role["text"], "400") and \
        e["shadow"] == f"{role['text']} 2px 0px 0px 0px inset"


def raised_button(e: dict, role: dict) -> bool:
    """The chosen button's look: raised, a `text` line, its words in `text`, bold."""
    return (e["bg"], e["border"], e["fg"], e["weight"]) == (role["raised"], role["text"], role["text"], "700")


def test_one_chosen_look_and_one_pointer_in_every_panel(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("whole",), checks)                   # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    role, s, n = seen["roles"], seen["settings"], seen["new"]                # the roles; the two panels
    b = s["boxes"]                                                           # heads and boxes
    # Catches: the settings still in one column with rules between its blocks, or a box in another order.
    assert [h[0] for h in b["heads"]] == ["Look", "Alerts", "Start"] and b["rules"] == ["rule rule-last"]
    assert [[w for w, _p in x["lines"]] for x in b["boxes"]] == [["Theme", "Font", "Text size", "Zoom"],
            ["Notifications", "Sound"], ["Open on"], ["More"], ["Corners", "Coloured labels", "Key menu", "Edge peek",
            "Remote typing"]]
    assert [x["rows"] for x in b["boxes"]][:1] == [8]                        # the palettes, the scene's families
    # Catches: a box drawn with another line, corner, padding or gap than the picture's.
    assert {x["border"] for x in b["boxes"]} == {f"1px {role['line']}"} and {x["radius"] for x in b["boxes"]} == {"0px"}
    assert {x["pad"] for x in b["boxes"]} == {"4px 4px"} and {p for x in b["boxes"] for _w, p in x["lines"]} == {"11px"}
    assert [round(x["top"] - h[1]) for x, h in zip(b["boxes"], b["heads"])] == [4, 4, 4]  # under its head
    assert [round(h[2] - x["bottom"]) for x, h in zip(b["boxes"], b["heads"][1:])] == [18, 18]  # to the next head
    # Catches: «More» without the gap above it.
    assert round(b["boxes"][3]["top"] - b["boxes"][2]["bottom"]) == 38       # 18, then 20 more
    # Catches: the chosen value still an inverse block, or two looks for it.
    assert raised_row(s["row"], role) and raised_button(s["button"], role)
    assert s["plain_row"]["bg"] == "rgba(0, 0, 0, 0)" and s["plain_button"]["bg"] == "rgba(0, 0, 0, 0)"
    # Catches: the pointer changing a colour, a weight or a place, with motion; or a chosen value losing its look.
    assert {**s["row_over"], "bg": None} == {**s["plain_row"], "bg": None, "x": s["row_over"]["x"], "y": s["row_over"]["y"]}
    assert s["row_over"]["bg"] == role["raised"] and s["row_over"]["motion"] == "0s"
    assert s["button_over"]["bg"] == role["raised"] and {**s["button_over"], "bg": None} == {**s["plain_button"], "bg": None}
    assert raised_button(s["chosen_over"], role)
    # Catches: «Coloured labels» on without the inverse block.
    assert [(c["bg"], c["fg"]) for c in s["coloured"]] == [(role["text"], role["ground"])] * 2
    # Catches: the new-session panel left with its inverse blocks, `↵ start` losing its fill under the pointer.
    assert raised_row(n["folder"], role) and n["count"]["fg"] == role["text"] and raised_button(n["choice"], role)
    assert n["folder_over"]["bg"] == role["raised"] and n["start_over"]["bg"] == role["text"]
    assert n["name"] is not None and raised_row(n["name"], role)
