"""Every element in the accent, counted by name (`look_a_page.ACCENT`), in headless Chrome on the fake app with the
scene `alive` at 1440×900, under reduced motion (no breath, no 120 ms change: each read is the drawn end). No session
is started: a selected row attaches the fake app's `cat`.

N1. Nothing selected, the keys in the list: the top bar's mark, the start card's mark, the three working dots; the
    same in `haides`, `haides-light`, `dark` and `light`.
N2. A row with two running subagents selected: the mark, the row's marker, the three dots, the two running marks of
    the strip, in the four palettes; and exactly one line where the keys are: none in the list, the line under the
    tabs for the pane and for the settings panel, the drawer's top line for its shell, the prompt's box when it is
    typed in (the strip under the panel then).
N3. The pointer on a glyph control: its icon, and nothing else more; on the handle between the list and the pane: its
    line.
N4. «Coloured labels»: the working marks (not the selected row's, which takes the ground) and the mark, nothing else.
N5. The session switcher opened by its chord from the terminal: its border is the one line (the line under the tabs
    goes out), its three working dots breathe as the list's, its marked entry takes no accent; over the manager the
    list keeps its own marker and dots, over the session alone only the box, its dots and the top bar's mark are lit.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_accent_count.py [--shots DIR]
"""
import asyncio                                                               # pauses
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.look_a_page import ACCENT, IN, TO_LIST, TO_TERM             # the count; where the keys are
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome; the manager
from tests.e2e.pane_page import command                                      # a command as a click sends it
from tests.e2e.shell_page import toggled                                     # the drawer
from tests.e2e.switcher_page import chord                                    # the switch's chord on the page
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.alive import ONE                                     # the row with subagents

pytestmark = pytest.mark.browser                                             # collected only with --e2e
PALETTES = ("haides", "haides-light", "dark", "light")                       # the four built in
MIDDLE = "(e => (r => [r.left + r.width / 2, r.top + r.height / 2])(e.getBoundingClientRect()))"  # an element's middle
CONTROL = "document.querySelector('#controls .ctl:not(.mark-ctl)')"           # a glyph control in the line


async def count(page) -> list:
    """The accent's elements now, sorted (their order is the document's, not the check's)."""
    await asyncio.sleep(0.2)                                                 # drawn
    return sorted(await page.eval(ACCENT))                                   # by name


async def palettes(page) -> dict:
    """The count in each palette, then `haides` again."""
    out = {}                                                                 # palette → count
    for name in PALETTES:                                                    # each
        assert (await command(page, "palette", {"name": name}))["ok"]       # set
        await until(page, f"window.__ade.state().settings.values.palette === {name!r}")
        out[name] = await count(page)                                        # what is lit
    assert (await command(page, "palette", {"name": "haides"}))["ok"]       # as it was
    return out


async def point(person, expression: str) -> None:
    """The pointer moved onto the middle of the element `expression` names."""
    x, y = await person.page.eval(f"{MIDDLE}({expression})")                 # where it is drawn
    await person.page.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y})


async def checks(person, _app) -> dict:
    """N1-N4, on one page."""
    page, seen = person.page, {}                                             # page 1; what was found
    await page.send("Emulation.setEmulatedMedia", {"features": [{"name": "prefers-reduced-motion", "value": "reduce"}]})
    await unfolded(person)                                                   # the manager, nothing selected
    await until(page, "!!document.querySelector('.start-act')")              # the start card drawn
    seen["rest"] = await palettes(page)                                      # N1
    await command(page, "select", {"session": ONE})                          # N2
    await until(page, "document.querySelectorAll('#strip .mark.alive').length === 2", 15.0)
    await until(page, "!window.__ade.state().terminal.card", 15.0)           # attached: the spinner's card gone
    await page.eval(TO_LIST); await until(page, f"{IN}('#sessions')")        # the keys in the list
    seen["list"] = await palettes(page)
    await person.shot("accent-rest")                                         # for a person to judge
    await page.eval(TO_TERM); await until(page, f"{IN}('#term')")            # the pane
    seen["term"] = await count(page)
    await toggled(person, True); seen["drawer"] = await count(page)          # the drawer's shell
    await toggled(person, False)
    await page.eval(TO_LIST); await until(page, f"{IN}('#sessions')")
    await page.eval("(document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'settings'})), 1)")
    await until(page, f"{IN}('#panel')"); seen["panel"] = await count(page)  # a panel, its own field has no line
    await person.shot("accent-keys-panel")
    await person.key("Escape"); await until(page, "document.getElementById('panel').hidden")
    await page.eval(TO_LIST); await until(page, f"{IN}('#sessions')")
    await person.key("n"); await until(page, f"{IN}('.prompt-box')")         # the prompt typed in
    seen["field"] = await count(page)
    await person.shot("accent-keys-field")
    await person.key("Escape"); await until(page, "document.getElementById('panel').hidden")
    await page.eval(TO_LIST); await until(page, f"{IN}('#sessions')")
    seen["label"] = await page.eval(f"{CONTROL}.getAttribute('aria-label')")  # N3
    await point(person, CONTROL); seen["control"] = await count(page)
    await person.shot("accent-touch-control")
    await point(person, "document.getElementById('handle-bar')"); seen["handle"] = await count(page)
    await person.shot("accent-touch-handle")
    await page.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": 720, "y": 450})  # away
    await command(page, "colours", {"value": "coloured"})                    # N4
    await until(page, "window.__ade.state().settings.values.colours === 'coloured'")
    seen["coloured"] = await count(page)
    await command(page, "colours", {"value": "quiet"})                       # back
    seen.update(await switcher_case(person))                                 # N5
    return seen


async def switcher_case(person) -> dict:
    """N5: the box opened from the terminal over the manager, then over the session alone."""
    page, seen = person.page, {}                                             # page 1; per case
    await until(page, "window.__ade.state().settings.values.colours === 'quiet'")  # the quiet look again
    for name in ("manager", "alone"):                                        # the list shown, then not
        if name == "alone":                                                  # the session alone
            await command(page, "fold"); await until(page, "document.getElementById('app').hasAttribute('data-alone')")
        await page.eval(TO_TERM); await until(page, f"{IN}('#term')")       # the keys in the terminal
        await chord(page); await until(page, f"{IN}('.switcher')")          # the box holds them
        seen[f"switcher-{name}"] = await count(page)                         # what is lit
        await person.shot(f"accent-switcher-{name}")                         # for a person to judge
        await person.key("Escape"); await until(page, f"{IN}('#term')")     # closed, the keys back
    return seen


def test_every_element_in_the_accent_is_counted_by_name(tmp_path, request):
    """N1-N4."""
    seen = run_pair(tmp_path, request, ("alive",), checks)                   # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    dots = ["row-dot"] * 3                                                   # the three working rows
    # Catches: the accent in a fifth place at rest, a palette that draws more or less, or a dot not drawn at work.
    assert seen["rest"] == {p: sorted(["bar-mark", "card-mark", *dots]) for p in PALETTES}
    work = ["bar-mark", "row-marker", *dots, "strip-mark", "strip-mark"]     # a row selected, the keys in the list
    # Catches: a line lit in the list, the selection or the strip's marks missing in a palette.
    assert seen["list"] == {p: sorted(work) for p in PALETTES}
    # Catches: two lines lit at once, the line of another region, or none where the keys are.
    assert (seen["term"], seen["drawer"]) == (sorted(work + ["tabs-line"]), sorted(work + ["shell-line"]))
    assert seen["panel"] == sorted(work[:-2] + ["tabs-line"])                # the strip is under the panel
    assert seen["field"] == sorted(work[:-2] + ["prompt-box-line"])
    # Catches: a control that does not light under the pointer, a handle that does not, or more lit with them.
    assert seen["control"] == sorted(work + [f"control:{seen['label']}"])
    assert seen["handle"] == sorted(work + ["handle-line"])
    # Catches: the quiet look's accent (the marker, a line, a touch) kept in «Coloured labels», or the selected dot.
    assert seen["coloured"] == sorted(["bar-mark", "row-dot", "row-dot", "strip-mark", "strip-mark"])
    # Catches: the tabs' line kept beside the box's, the mark drawn in the accent, the box's working dots not lit.
    assert seen["switcher-manager"] == sorted(work + ["switcher-line"] + dots)  # the list's and the box's dots
    assert seen["switcher-alone"] == sorted(["bar-mark", "switcher-line", *dots])  # the box alone
