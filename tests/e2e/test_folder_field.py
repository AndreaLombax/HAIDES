"""The «another folder» field as a shell's line, on the page («an auto completion of the
most used path, just like we do in our zsh terminal; tab should be a completion key»). On the fake app with the scene
`field` in headless Chrome at 1440×900, with real key presses, the field clicked first and the focus checked before
any text is typed (a letter typed outside a field is a command of the key map): every line of the task's table
(`tests/unit/model/test_complete_shell.TABLE`), Tab and Enter each from the typed text, the field's value, the dim
line's `data-line`, the grey rest, whether the list is shown and its rows, whether the page sent a `start`; Enter in
the prompt and the `↵ start` button with `bil` in the field; while typing no list; Tab, Tab, Shift+Tab with no wait;
↓ and ↑ between the field and the prompt; the walk and Esc; the completion list at `~/eight/` and `~/nine/`, nothing
under it moving at any notch. A start the page sends is held by the test (answered «held by the test», never run),
except the two the table says are refused by the start itself. No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_folder_field.py [--shots DIR]
"""
import asyncio                                                               # pauses
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import SHIFT                                              # Shift+Tab
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.test_settings import click                                    # a real click
from tests.e2e.test_window import until                                      # a page condition
from tests.unit.model.test_complete_shell import TABLE                       # the task's table, line for line

pytestmark = pytest.mark.browser                                             # collected only with --e2e
FIELD = "document.querySelector('.other-folder')"                            # the field
SAID = "(e => e ? (e.dataset.line === undefined ? null : e.dataset.line) : null)(document.querySelector('.panel-new > .folder-said'))"
GREY = "document.querySelector('.other-ghost .ghost-rest').textContent"      # the grey rest as drawn
OPEN = "!document.querySelector('.folder-list').hidden"                       # the list shown
ROWS = "[...document.querySelectorAll('.folder-list .folder-name:not(.cut)')].map((e) => e.textContent)"
ON = "(e => e && e.textContent)(document.querySelector('.folder-list .folder-name.on'))"  # the highlighted row
ACTIVE = "(e => e.id || e.className)(document.activeElement)"                # where the focus is
PROBLEM = "document.querySelector('.panel-new > .problem').textContent"      # what the panel says under the prompt
HOLD = """(() => { window.__started = []; window.__let = false; const f = window.fetch;
  window.fetch = (url, opts) => { let b = null; try { b = JSON.parse((opts && opts.body) || 'null'); } catch (e) {}
    if (b && b.name === 'start') { window.__started.push(b.args.folder);
      if (!window.__let) return Promise.resolve(new Response(JSON.stringify({ok: false, error: 'held by the test'}),
        {headers: {'Content-Type': 'application/json'}})); }
    return f(url, opts); };
  window.__listShown = false; new MutationObserver(() => { if (!document.querySelector('.folder-list')?.hidden)
    window.__listShown = true; }).observe(document.body, {subtree: true, attributes: true, childList: true});
  return 1; })()"""                                                          # starts held and recorded; the list watched
FRAMES = "new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(() => r(1))))"  # laid out, drawn
REFUSED = ("zzz", "~/nowhere/x")                                             # their start is sent, and refused


async def fresh(person, text: str) -> None:
    """The field clicked and its focus checked, emptied, then `text` typed key by key; the dim line of that text
    awaited (an empty one for an empty field)."""
    page = person.page                                                       # the page
    await click(person, ".other-folder")                                     # a real click on the field
    assert await page.eval(f"document.activeElement === {FIELD}"), "the field has no focus: nothing is typed"
    await page.eval(f"(e => (e.value = '', e.dispatchEvent(new Event('input')), 1))({FIELD})")  # emptied
    await until(page, f"!({OPEN})")                                          # nothing open
    await page.eval("(window.__listShown = false, 1)")                       # watched from here
    if text:                                                                 # typed with real keys
        await person.type(text)
    await asyncio.sleep(0.45)                                                # the pause, then the answer


async def said(page, expected: str) -> "str | None":
    """The dim line once it reads `expected`, or what it reads at the deadline."""
    try:
        await until(page, f"({SAID}) === {json.dumps(expected)}", 3.0)       # drawn
    except AssertionError:                                                   # not reached: what is there is said
        pass
    return await page.eval(SAID)                                             # as drawn


async def one_line(person, line: tuple) -> dict:
    """One line of the table: typed, then Tab; typed again, then Enter."""
    page, (text, dim, _grey, _tab, rows, enter, start) = person.page, line   # the page; the line
    await fresh(person, text)                                                # typed
    seen = {"said": await said(page, dim), "grey": await page.eval(GREY), "typing-open": await page.eval("window.__listShown")}
    await person.key("Tab")                                                  # completes, or opens
    await asyncio.sleep(0.6)                                                 # acted
    seen.update({"tab": await page.eval(f"{FIELD}.value"), "open": await page.eval(OPEN), "rows": await page.eval(ROWS),
                 "active": await page.eval(ACTIVE)})
    if seen["open"]:                                                         # the list closed again
        await person.key("Escape")
    await page.eval("(window.__started = [], 1)")                            # what this Enter sends
    await page.eval(f"(window.__let = {json.dumps(text in REFUSED)}, 1)")      # the two refused by the start itself
    await fresh(person, text)                                                # typed again
    await said(page, dim)                                                    # its answer drawn
    await person.key("Enter")                                                # complete first, then start
    await asyncio.sleep(1.0)                                                 # acted, the start answered
    seen.update({"enter": await page.eval(f"{FIELD}.value"), "started": await page.eval("window.__started"),
                 "problem": await page.eval(PROBLEM)})
    await page.eval("(window.__let = false, 1)")                             # held again
    return seen                                                              # for the assertions


async def open_panel(person) -> None:
    """The manager at 1440×900, the starts held, the panel as `+` opens it."""
    page = person.page                                                       # the page
    await unfolded(person)                                                   # 1440×900
    await until(page, "window.__ade.state().panels.folders.length === 4")    # the scene's rows listed
    await page.eval(HOLD)                                                    # starts held and recorded
    await page.eval("(document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'new'})), 1)")  # `+`
    await until(page, "!!document.querySelector('.panel-new .other-box')")   # open


async def table(person, _app) -> dict:
    """Every line of the table."""
    await open_panel(person)                                                 # open
    out = {}                                                                 # line → what was seen
    for line in TABLE:                                                       # in order
        out[line[0] or "empty"] = await one_line(person, line)
        if await person.page.eval("document.getElementById('panel').hidden"):  # closed by mistake: said, reopened
            out[line[0] or "empty"]["closed"] = True
            await person.page.eval("(document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'new'})), 1)")
    await person.shot("folder-field-table")
    return out


def test_every_line_of_the_table_typed(tmp_path, request):
    """What each key writes, whether a start is sent, whether the list is open."""
    seen = run_pair(tmp_path, request, ("field",), table)                    # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    for text, dim, grey, tab, rows, enter, start in TABLE:                   # each line
        got = seen[text or "empty"]                                          # what the page did
        # Catches: a dim line, a grey rest or a Tab of the page that is not the answer's (a rule in the page), a
        # list opened while typing, Tab leaving the field.
        assert (got["said"], got["grey"] or None, got["typing-open"]) == (dim, grey, False), text
        assert (got["tab"], got["open"], got["active"]) == (tab or text, rows is not None, "other-folder"), text
        assert rows is None or got["rows"] == rows, text
        # Catches: Enter starting where it should complete (a bare text), or not starting on a folder's whole path.
        assert (got["enter"], got["started"]) == ((enter or text), [start] if start else []), text
        assert not got.get("closed"), text                                   # the panel stayed open
    # Catches: a refused start not said, or said in other words than the start's own.
    assert seen["zzz"]["problem"].startswith("the folder '/home/user/zzz' cannot be used")
    assert seen["~/nowhere/x"]["problem"].startswith("the folder '/home/user/nowhere/x' cannot be used")


async def keys_and_buttons(person, _app) -> dict:
    """Enter in the prompt and the button with `bil`; a second Enter; ↓ ↑; Tab, Tab, Shift+Tab; the walk and Esc."""
    page, seen = person.page, {}                                             # the page; what was found
    await open_panel(person)                                                 # open
    await fresh(person, "bil")                                               # `bil` in the field
    await click(person, ".first-prompt")                                     # the prompt, the field still chosen
    await person.key("Enter")                                                # Enter in the prompt
    await asyncio.sleep(0.8)
    seen["prompt-enter"] = [await page.eval(f"{FIELD}.value"), await page.eval("window.__started")]
    await fresh(person, "bil")                                               # again
    await click(person, ".panel-new .act.start")                             # the button
    await asyncio.sleep(0.8)
    seen["button"] = [await page.eval(f"{FIELD}.value"), await page.eval("window.__started")]
    await click(person, ".other-folder")                                     # back in the field, focus checked
    assert await page.eval(f"document.activeElement === {FIELD}")
    await person.key("Enter")                                                # the second Enter
    await asyncio.sleep(0.8)
    seen["second"] = await page.eval("window.__started")                     # one start, absolute
    await fresh(person, "~/code")                                            # ↓ to the prompt, ↑ back
    await person.key("ArrowDown")
    seen["down"] = [await page.eval(ACTIVE), await page.eval("document.querySelector('.other-box').classList.contains('chosen')")]
    await person.key("ArrowUp")
    seen["up"] = await page.eval(ACTIVE)
    await fresh(person, "~/code/")                                           # Tab, Tab, Shift+Tab, no wait between
    for key, mods in (("Tab", 0), ("Tab", 0), ("Tab", SHIFT)):
        await person.key(key, mods)
    await asyncio.sleep(0.8)
    seen["quick"] = [await page.eval(f"{FIELD}.value"), await page.eval(ON), await page.eval(OPEN)]
    await person.key("Escape")                                               # the walk given back, the list closed
    await asyncio.sleep(0.3)
    seen["esc"] = [await page.eval(f"{FIELD}.value"), await page.eval(OPEN), await page.eval("!document.getElementById('panel').hidden")]
    await click(person, ".other-folder")                                     # the focus checked again
    assert await page.eval(f"document.activeElement === {FIELD}")
    await person.key("Escape")                                               # no list: the panel closes
    seen["esc-panel"] = await until(page, "document.getElementById('panel').hidden")
    return seen


def test_the_keys_the_prompt_and_the_button(tmp_path, request):
    """«Complete first» from every start; ↓ ↑; keys in order; Esc."""
    seen = run_pair(tmp_path, request, ("field",), keys_and_buttons)         # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")
    # Catches: Enter in the prompt or the button starting a bare text.
    assert seen["prompt-enter"] == ["~/code/billing", []] and seen["button"] == ["~/code/billing", []]
    # Catches: the second Enter writing again, or a start sent `~/…` (it takes the absolute folder).
    assert seen["second"] == ["/home/user/code/billing"]
    # Catches: ↓ choosing a row of the table (or leaving the field unchosen), ↑ not giving the keys back.
    assert seen["down"] == ["new-first-prompt", True] and seen["up"] == "other-folder"
    # Catches: keys pressed while an answer is awaited acting out of order (Tab opens, Tab walks to the first row,
    # Shift+Tab walks back round to the last).
    assert seen["quick"] == ["~/code/shop-app", "shop-app", True]
    # Catches: Esc keeping the walked row, or closing the panel with the list; a second Esc not closing the panel.
    assert seen["esc"] == ["~/code/", False, True] and seen["esc-panel"] is True


LIST = """(() => { const q = (s) => document.querySelector(s), r = (e) => Math.round(e.getBoundingClientRect().height * 10) / 10;
  const names = q('.folder-names'), body = names.querySelector('.list-body'), more = names.querySelector('.list-more');
  const b = body.getBoundingClientRect(), whole = [...body.children].filter((e) => { const k = e.getBoundingClientRect();
    return !e.hidden && k.top >= b.top - 0.5 && k.bottom <= b.bottom + 0.5; }).length;
  return { names: r(names), whole, hint: more.hidden ? null : more.textContent,
    prompt: Math.round(q('.prompt-box').getBoundingClientRect().top * 10) / 10, start: Math.round(q('.panel-new .act.start').getBoundingClientRect().top) }; })()"""


async def lists(person, _app) -> dict:
    """The completion list at `~/eight/` and `~/nine/`, at every notch down and back up."""
    page, seen = person.page, {}                                             # the page; what was found
    await open_panel(person)                                                 # open
    for text in ("~/eight/", "~/nine/"):                                     # eight rows, then nine
        await fresh(person, text)                                            # typed
        await person.key("Tab")                                              # the list opens
        await until(page, OPEN)
        await page.eval(FRAMES)
        x, y = await page.eval("(r => [r.left + r.width / 2, r.top + r.height / 2])(document.querySelector('.folder-names .list-body').getBoundingClientRect())")
        notches = [await page.eval(LIST)]                                    # as opened
        for delta in [100] * 3 + [-100] * 3:                                 # down past the end, then back
            await page.wheel(x, y, delta)
            await page.eval(FRAMES)
            notches.append(await page.eval(LIST))
        seen[text] = notches
        await person.shot(f"folder-field-{text.strip('~/')}")
        await person.key("Escape")                                           # the list closed
    return seen


def test_the_completion_list_keeps_its_height(tmp_path, request):
    """Eight rows and no hint's line; nine: eight rows and the hint's line."""
    seen = run_pair(tmp_path, request, ("field",), lists)                    # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")
    eight, nine = seen["~/eight/"], seen["~/nine/"]                          # the two lists
    # Catches: a list that keeps the bound's height with fewer rows, or cuts its eighth row.
    assert (eight[0]["names"], eight[0]["whole"], eight[0]["hint"]) == (192, 8, None)
    # Catches: a ninth row hidden silently, or the hint's line given back at the end (the list growing or shrinking).
    assert (nine[0]["names"], nine[0]["whole"], nine[0]["hint"]) == (214, 8, "… 1 more")
    for notches in (eight, nine):                                            # every notch
        assert {(n["names"], n["prompt"], n["start"]) for n in notches} == {(notches[0]["names"], notches[0]["prompt"],
                                                                             notches[0]["start"])}
