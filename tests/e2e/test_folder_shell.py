"""«Another folder» completes as the person's shell does (in the person's words: «Another folder do not use the
autocompletion i want: i want the same that my zsh uses»). On the fake app with the scene `folders` in headless
Chrome at 1440×900:
the grey rest drawn dim after the typed text (never in the field), → and End writing what the dim line says, never a
last `/`; the folders sessions run in first, equal counts by the latest start; no grey when the case differs; a part
of a name listed when no name begins with it; Tab opens the list, then Tab, Tab, Shift+Tab walk it, and a typed `/`
goes on from the name reached; Esc gives back what was typed before the walk; a long folder's grey drawn where the
field's scrolled text stands. The field is clicked and its focus checked before anything is typed. No session is
started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_folder_shell.py [--shots DIR]
"""
import asyncio                                                               # a pause
import json                                                                  # values written into page scripts

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import SHIFT                                              # Shift+Tab
from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome
from tests.e2e.test_folder_complete import FIELD, SAID, SENT, focus_field, listed, typed  # the field's helpers
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.folders import LONG                                  # the scene's long folder (made up)

pytestmark = pytest.mark.browser                                             # collected only with --e2e
LONG_SHOWN = "~" + LONG[len("/home/user"):]                                  # as the person reads it
GHOST = """(() => { const g = document.querySelector('.other-ghost'), f = document.querySelector('.other-folder');
  const [typed, rest] = g.children, box = (e) => e.getBoundingClientRect();
  return { typed: typed.textContent, rest: rest.textContent, field: f.value, inField: f.value.includes(rest.textContent)
    && rest.textContent !== '', restLeft: Math.round(box(rest).left - box(typed).right),
    start: Math.round(box(typed).left - box(f).left), font: getComputedStyle(g).font === getComputedStyle(f).font,
    scroll: [g.scrollLeft, f.scrollLeft], restColour: getComputedStyle(rest).color }; })()"""  # the grey rest as drawn
ON = "(e => e && e.textContent)(document.querySelector('.folder-list .folder-name.on'))"  # the highlighted name
OPEN = "!document.querySelector('.folder-list').hidden"                       # the list shown
ALL = "[...document.querySelectorAll('.folder-list .folder-name:not(.cut)')].map((e) => e.textContent)"  # every row
DIM = "(n => { const d = document.createElement('div'); d.style.color = 'var(--dim)'; document.body.append(d); " \
      "const c = getComputedStyle(d).color; d.remove(); return c; })()"        # the dim role, as drawn


async def ghost(page, rest: str, timeout: float = 3.0) -> dict:
    """The grey rest once it reads `rest` (an empty one: none), or as drawn at the deadline."""
    try:
        await until(page, f"document.querySelector('.other-ghost .ghost-rest').textContent === {json.dumps(rest)}",
                    timeout)                                                 # drawn
    except AssertionError:                                                   # not reached: what is there is said
        pass
    return await page.eval(GHOST)                                            # as drawn


async def suggestions(person, seen: dict) -> None:
    """The grey rest and its two keys; the used folders' order; none when the case differs; a middle part."""
    page = person.page                                                       # the page
    await typed(person, "")                                                  # an empty field: Tab lists the used
    await person.key("Tab")                                                  # folders in their one order
    await until(page, OPEN)
    seen["used"] = (await page.eval(ALL))[:3]                                # the first three
    await person.key("Escape")                                               # closed
    await typed(person, "~/work/b")                                          # a folder the sessions run in
    seen["work"] = await ghost(page, "illing")                               # the used one: grey
    await person.key("ArrowRight")                                           # → writes it
    seen["right"] = [await until(page, f"{FIELD} === '~/work/billing' && {FIELD}"), await ghost(page, "")]
    await person.key("End")                                                  # a folder: nothing more to write
    await asyncio.sleep(0.4)
    seen["end"] = await page.eval(FIELD)
    await typed(person, "~/work/k")                                          # one session there
    seen["k"] = (await ghost(page, "iln"))["rest"]                           # the used folder
    await typed(person, "~/work/B")                                          # the case differs
    seen["case"] = [await until(page, f"{SAID} === '~/work/billing' && {SAID}"), (await ghost(page, ""))["rest"]]
    await typed(person, "~/work/ledger")                                     # a part of two names
    await person.key("Tab")                                                  # the list, nothing to add
    seen["middle"] = [await listed(page, ["old-ledger-tools", "team-ledger-api"]), (await ghost(page, ""))["rest"]]
    await person.key("Escape")                                               # closed
    await typed(person, "~/a")                                               # no session folder there: an entry
    seen["name"] = (await ghost(page, "b"))["rest"]                          # the first one, no `/`


async def walking(person, seen: dict) -> None:
    """Tab (the list), Tab, Tab, Shift+Tab, a typed `/`; then Tab, Tab, Tab, Esc."""
    page = person.page                                                       # the page
    await typed(person, "~/work/o")                                          # two names, nothing to complete
    steps = []                                                               # the field and the highlight, each step
    for key, modifiers in (("Tab", 0), ("Tab", 0), ("Tab", 0), ("Tab", SHIFT)):  # opens; walks; walks; back
        await person.key(key, modifiers)
        await asyncio.sleep(0.3)
        steps.append([await page.eval(FIELD), await page.eval(ON), await page.eval(OPEN)])
    seen["walk"] = steps
    await person.type("/")                                                   # into the name reached
    seen["slash"] = [await until(page, f"{FIELD} === '~/work/old-ledger-tools/' && {FIELD}"),
                     await until(page, f"(t => t === '~/work/old-ledger-tools' && t)({SAID})")]
    await typed(person, "~/work/o")                                          # again
    for _ in range(3):                                                       # opens; old-ledger-tools; orbit
        await person.key("Tab")
    await person.key("Escape")                                               # given back, the list closed
    await asyncio.sleep(0.3)
    seen["esc"] = [await page.eval(FIELD), await page.eval(OPEN), await page.eval("!document.getElementById('panel').hidden")]


async def long_folder(person, seen: dict) -> None:
    """The long folder's grey, taken whole; its grey drawn where the field's scrolled text stands."""
    page = person.page                                                       # the page
    await typed(person, "~/work/a")                                          # the long one begins so
    seen["long"] = (await ghost(page, LONG_SHOWN[len("~/work/a"):]))["rest"]
    await person.key("End")                                                  # taken
    seen["long-taken"] = [await until(page, f"{FIELD} === {json.dumps(LONG_SHOWN)} && {FIELD}"), await ghost(page, "")]
    await typed(person, LONG_SHOWN[:-3])                                     # longer than the field: it scrolls
    seen["long-scrolled"] = await ghost(page, LONG_SHOWN[-3:])               # the last three letters, grey


async def kept_form(person, seen: dict) -> None:
    """Tab on `~/wo` and on its absolute form; then a start from `~/work/`."""
    page = person.page                                                       # the page
    await typed(person, "/home/user/wo")                                     # typed absolute
    await person.key("Tab")                                                  # completed
    seen["absolute"] = await until(page, f"{FIELD} === '/home/user/work/' && {FIELD}")
    await typed(person, "~/wo")                                              # typed under `~`
    await page.eval(SENT)                                                    # what a start sends, from here
    await person.key("Tab")                                                  # completed, still under `~`
    seen["home"] = await until(page, f"({FIELD}.startsWith('~/work') || {FIELD}.startsWith('/')) && {FIELD}")
    await asyncio.sleep(0.5)                                                 # its answer read
    seen["line"] = await page.eval("document.querySelector('.panel-new > .launch-line').dataset.line")
    await person.key("Enter")                                                # a folder: a start from it
    seen["sent"] = await until(page, "window.__started.length && window.__started", 5.0)


async def checks(person, app) -> dict:
    """The panel open, the field chosen; then the grey rest, the walk, the long folder, the form kept."""
    page, seen = person.page, {}                                             # the page; what was found
    await page.viewport(1440, 900)                                           # the drawn window's size
    await until(page, "window.__ade.state().panels.folders.length === 15")   # the scene's rows listed
    await page.eval("(document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'new'})), 1)")  # `+`
    await until(page, "!!document.querySelector('.panel-new .other-box')")   # open
    await focus_field(person)                                                # the field, chosen, focus checked
    seen["dim"] = await page.eval(DIM)                                       # the dim role
    await suggestions(person, seen)
    await person.shot("folder-suggestion")
    await walking(person, seen)
    await long_folder(person, seen)
    await person.shot("folder-long")
    await kept_form(person, seen)
    return seen                                                              # for the assertions


def test_another_folder_completes_as_the_shell_does(tmp_path, request):
    """The shell's completion, as the field reads it."""
    seen = run_pair(tmp_path, request, ("folders",), checks)                 # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: equal counts ordered by path (`billing` before `shop-api`): the field orders them by the
    # latest start (the table under it still orders them by path).
    assert seen["used"] == ["~/work/shop-api", "~/work/billing", "~/work/docs-site"]
    work = seen["work"]                                                      # the first grey rest
    # Catches: a grey rest written into the field (the person's text changed under them), drawn elsewhere than right
    # after the typed text, in another font, or not dim.
    assert (work["field"], work["typed"], work["rest"], work["inField"]) == ("~/work/b", "~/work/b", "illing", False)
    assert (work["restLeft"], work["start"], work["font"], work["restColour"]) == (0, 0, True, seen["dim"])
    # Catches: → not writing the dim line's folder, or a last `/` offered after it: only Tab writes one.
    assert seen["right"][0] == "~/work/billing" and seen["right"][1]["rest"] == "" and seen["end"] == "~/work/billing"
    # Catches: the folders sessions run in not offered first (the name `kiln` is also listed), or the entries unused.
    assert seen["k"] == "iln" and seen["name"] == "b"
    # Catches: a grey rest that would rewrite a typed letter (`B` → `billing`), or matching that keeps the case.
    assert seen["case"] == ["~/work/billing", ""]
    # Catches: a part of a name not accepted when no name begins with it.
    assert seen["middle"] == [["old-ledger-tools", "team-ledger-api"], ""]
    # Catches: Tab not opening the list first, not walking it then, Shift+Tab not going back, the list closed by the
    # walk. (each step written in the form typed, `~/…`)
    assert seen["walk"] == [["~/work/o", None, True], ["~/work/old-ledger-tools", "old-ledger-tools", True],
                            ["~/work/orbit", "orbit", True], ["~/work/old-ledger-tools", "old-ledger-tools", True]]
    # Catches: a typed `/` not going on from the name reached.
    assert seen["slash"] == ["~/work/old-ledger-tools/", "~/work/old-ledger-tools"]
    # Catches: Esc keeping the walked name, leaving the list open, or closing the panel with it.
    assert seen["esc"] == ["~/work/o", False, True]
    # Catches: the long folder cut when taken, a `/` offered after it, or its grey drawn away from the field's
    # own scrolled text.
    assert seen["long"] == LONG_SHOWN[len("~/work/a"):]
    assert seen["long-taken"][0] == LONG_SHOWN and seen["long-taken"][1]["rest"] == ""
    scrolled = seen["long-scrolled"]                                         # the field scrolled to its end
    assert scrolled["rest"] == LONG_SHOWN[-3:] and scrolled["scroll"][0] == scrolled["scroll"][1] > 0
    # Catches: Tab rewriting `~/wo` into the home's path (the person's shell keeps `~/`), an
    # absolute text turned into `~`, the command line showing another form, or a start sent `~/…` (it takes the
    # absolute folder).
    assert seen["absolute"] == "/home/user/work/" and seen["home"] == "~/work/"
    assert seen["line"] == "claude --bg · ~/work/ · edits in place"          # nothing chosen: auto
    assert seen["sent"] == ["/home/user/work/"]
