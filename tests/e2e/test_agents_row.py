"""The new-session panel's last row, which opens Claude Code's agent view in the pane, in headless Chrome at 1440×900 on
the fake app with the scene `agents_row`, with and without the scene `elsewhere` (sessions that run elsewhere) and with
and without a past conversation in the folder: the row is the panel's end; ↓ along the chain reaches it and ↑ leaves it
to the stop it came from; ↵ with the field empty sends `agent-view` in the folder the panel opened on, a folder typed in
the field is that folder, a mouse press with a table row chosen is that row's folder; the model and the effort go as
the rows show them; the panel closes when the view shows and not before; a refusal's words are drawn in the row's block
and the panel stays; a start pressed while the view is open closes the panel only when the launch shows. No session is
started: the scene's pty draws a made-up view.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_agents_row.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.choice_page import choose                                     # a real press on a model and an effort
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import settle                                       # a pause
from tests.e2e.test_edit_mode import SENT, TAKE                              # every command and its arguments
from tests.e2e.test_settings import click                                    # a real click in an element's middle
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.agents_row import BOOKS, GARDEN, GONE, PLAIN, VIEW_TEXT, WORKS  # the scene's facts

pytestmark = pytest.mark.browser                                             # collected only with --e2e
OPEN_NEW = "(document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'new'})), 1)"  # `+`
HIDDEN = "document.getElementById('panel').hidden"                          # the panel closed
CLOSED = """(() => { if (!window.__closed) { window.__closed = []; new MutationObserver(() => {
  if (document.getElementById('panel').hidden) window.__closed.push(window.__ade.state().terminal.kind); }).observe(
  document.getElementById('panel'), {attributes: true, attributeFilter: ['hidden']}); } return 1; })()"""  # the pane's
                                                                             # kind each time the panel closes
END = """(() => { const p = document.getElementById('panel'), last = p.lastElementChild;
  const shown = [...p.children].filter((e) => !e.hidden && e.getBoundingClientRect().height > 0);
  const above = shown[shown.length - 2].getBoundingClientRect().bottom, row = p.querySelector('.agents-row');
  return [last.className, shown[shown.length - 1] === last, row.getBoundingClientRect().top >= above,
    [...row.querySelectorAll('.agents-name, .agents-what, .agents-open')].map((e) => e.textContent),
    shown.map((e) => e.className)]; })()"""                                # the panel's end, as drawn
WHERE = """(() => { const a = document.activeElement, at = (s) => [...document.querySelectorAll(s)].findIndex(
  (r) => r.classList.contains('chosen'));
  return [a ? a.className.split(' ')[0] : null, at('#panel .panel-resume .history-row'), at('#panel .elsewhere-row'),
    !!document.querySelector('#panel .agents-row.chosen')]; })()"""       # the stop that has the keys
SAID = "document.querySelector('#panel .agents-said').textContent"           # the row's words
FIELD = "document.querySelector('.other-folder').focus()"                    # the field chosen (as a click on it)
KIND = "window.__ade.state().terminal.kind"                                  # what the pane runs
ROW_BOX = "document.querySelector('#panel .agents-row').getBoundingClientRect()"  # the row as drawn
INSIDE = f"""(() => {{ const p = document.getElementById('panel').getBoundingClientRect(), r = {ROW_BOX};
  return [r.top >= p.top - 0.5 && r.bottom <= p.bottom + 0.5, Math.round(r.top), Math.round(r.bottom),
    Math.round(p.bottom), document.getElementById('panel').scrollTop]; }})()"""  # the row inside the panel's box
SCROLL = "(v => (document.getElementById('panel').scrollTop = v, 1))({})"    # the panel scrolled to a place
HELD = """(() => { const p = document.getElementById('panel').getBoundingClientRect(),
  b = document.querySelector('#panel .panel-agents').getBoundingClientRect();
  const c = document.querySelector('#panel .panel-resume .history-row.chosen, #panel .elsewhere-row.chosen');
  const r = c && c.getBoundingClientRect();
  return r ? [r.top >= p.top - 0.5 && r.bottom <= b.top + 0.5, Math.round(r.bottom), Math.round(b.top)]
    : [null, null, Math.round(b.top)]; })()"""                              # the chosen row above the held block
COVER = """(() => { const b = document.querySelector('#panel .panel-agents'), br = b.getBoundingClientRect();
  const d = document.createElement('div'); d.style.background = 'var(--ground)'; document.body.append(d);
  const ground = getComputedStyle(d).backgroundColor; d.remove();
  const under = [...document.querySelectorAll('#panel .elsewhere-row, #panel .panel-resume .history-row')]
    .map((e) => e.getBoundingClientRect()).find((r) => r.bottom > br.top + 1 && r.top < br.bottom - 1);
  if (!under) return [getComputedStyle(b).backgroundColor, ground, null, null, null];
  const x = (Math.max(under.left, br.left) + Math.min(under.right, br.right)) / 2;
  const y = (Math.max(under.top, br.top) + Math.min(under.bottom, br.bottom)) / 2, hit = document.elementFromPoint(x, y);
  return [getComputedStyle(b).backgroundColor, ground, !!hit && !!hit.closest('.panel-agents'), x, y]; })()"""
LAST = """(() => { const rows = document.querySelectorAll('#panel .elsewhere-row'), l = rows[rows.length - 1];
  const b = document.querySelector('#panel .panel-agents').getBoundingClientRect();
  return [Math.round(l.getBoundingClientRect().bottom), Math.round(b.top),
    Math.round(document.querySelector('#panel .elsewhere-list').getBoundingClientRect().bottom)]; })()"""


async def open_panel(page, elsewhere: int) -> None:
    """`+`: the panel, its last row drawn and its `elsewhere` rows answered."""
    await page.eval(OPEN_NEW)                                                # opened
    await until(page, "document.querySelector('#panel .agents-row') !== null", 10.0)  # the row
    await until(page, f"document.querySelectorAll('#panel .elsewhere-row').length === {elsewhere}", 10.0)
    await settle(0.5)                                                        # the answers settled


async def walk(person, keys: "list[str]") -> list:
    """Each key pressed in turn; after each, the stop that has the keys."""
    got = []                                                                 # step by step
    for key in keys:                                                         # in order
        await person.key(key); await settle(0.25)                            # pressed, drawn
        got.append(await person.page.eval(WHERE))                            # where the keys are
    return got                                                               # every stop


async def typed(person, text: str, rows: int) -> None:
    """The field chosen and `text` typed in it; the past conversations answered for it (`rows` of them)."""
    await person.page.eval(FIELD)                                            # the field chosen
    await person.type(text)                                                  # a whole folder
    await until(person.page, f"document.querySelectorAll('#panel .panel-resume .history-row').length === {rows}", 10.0)
    await settle(0.4)                                                        # its answer drawn


async def pressed(person, press) -> list:
    """`press()` run, then the panel closed and the view in the pane: the `agent-view` sent, and the pane's kind at the
    moment the panel closed."""
    page = person.page                                                       # the page
    await page.eval(TAKE)                                                    # nothing recorded before
    await press()                                                            # the press
    await until(page, HIDDEN, 10.0)                                          # the panel closed
    await until(page, f"{KIND} === 'agents'", 10.0)                          # the view in the pane
    return [[a for n, a in await page.eval(TAKE) if n == "agent-view"], (await page.eval("window.__closed"))[-1]]


async def both_drawn(page) -> None:
    """The past conversations of the panel's first folder drawn under the start (two rows), with «elsewhere»."""
    await until(page, "document.querySelectorAll('#panel .panel-resume .history-row').length === 2", 10.0)
    await settle(0.3)                                                        # laid out


async def press_centre(person) -> list:
    """A real mouse press at the row's centre, wherever it is drawn: the `agent-view` it sent (none: the press reached
    nothing there); once one was sent, the panel closed and the view in the pane."""
    page = person.page                                                       # the page
    await page.eval(TAKE)                                                    # nothing recorded before
    x, y = await page.eval(f"(r => [r.left + r.width / 2, r.top + r.height / 2])({ROW_BOX})")  # its centre
    await page.mouse(x, y); await settle(1.0)                                # pressed and released there
    sent = [a for n, a in await page.eval(TAKE) if n == "agent-view"]        # what it sent
    if sent:                                                                 # it reached the row
        await until(page, HIDDEN, 10.0); await until(page, f"{KIND} === 'agents'", 10.0)  # closed; the view shown
    return sent                                                              # as sent


async def with_elsewhere(person, _app) -> dict:
    """Three sessions elsewhere: the end, the chain with and without a past conversation, ↵ with the field empty,
    the view in the pane, then a start while it is open."""
    page, seen = person.page, {}                                             # the page; what was found
    await unfolded(person, WORKS)                                            # the garden's session selected
    await page.eval(SENT); await page.eval(CLOSED)                           # every command; every close
    await open_panel(page, 3)                                                # the panel
    await page.eval("(p => (p.scrollTop = p.scrollHeight, 1))(document.getElementById('panel'))")  # its end in sight
    await settle(0.2)                                                        # scrolled
    seen["end"] = await page.eval(END)                                       # its end, scrolled to it
    await person.shot("agents-row-01-panel-end")                            # the row under «elsewhere»
    await typed(person, "~/garden", 2)                                       # a folder with two past conversations
    seen["chain_past"] = await walk(person, ["ArrowDown"] * 7 + ["ArrowUp"])  # prompt, 2 + 3 rows, the row; ↑
    await person.key("Escape"); await until(page, HIDDEN)                    # closed from «elsewhere»
    await open_panel(page, 3)                                                # again, the field empty
    await page.eval(FIELD)                                                   # the field chosen, empty: no past
    await choose(person, "opus", "high")                                     # what the rows show
    seen["chain_none"] = await walk(person, ["ArrowDown"] * 5 + ["ArrowUp", "ArrowDown"])  # prompt, 3 rows, the row
    seen["empty"] = await pressed(person, lambda: person.key("Enter"))       # ↵ on the row
    seen["screen"] = await person.wait_screen(lambda s: VIEW_TEXT in s) is not None  # the made-up view drawn
    await person.shot("agents-row-02-view-in-the-pane")                     # the pane with the view
    await open_panel(page, 3)                                                # the panel over the view
    await choose(person, "haiku", "low")                                     # a start's choice
    await page.eval(TAKE)                                                    # nothing recorded before
    await person.key("Enter")                                                # ↵ start in the garden
    await until(page, HIDDEN, 15.0)                                          # closed once the launch shows
    seen["start"] = [[n for n, _a in await page.eval(TAKE) if n in ("start", "agent-view")],
                     (await page.eval("window.__closed"))[-1]]               # what was sent; the kind at the close
    await open_panel(page, 3); await both_drawn(page)                        # just opened, not scrolled
    await person.shot("agents-row-05-panel-just-opened")                    # the row in sight at the box's foot
    return seen


def test_the_last_row_with_sessions_elsewhere(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("agents_row", "elsewhere"), with_elsewhere)  # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: a row that is not the panel's last block, drawn over «elsewhere», or with other words.
    assert seen["end"][:4] == ["panel-agents", True, True, ["Claude Code's agent view", "↵ open it",
                               "every background session, in Claude Code's own list"]]
    # Catches: ↓ that cannot reach the row past the past conversations and «elsewhere», or ↑ that skips «elsewhere».
    assert seen["chain_past"] == [["first-prompt", -1, -1, False], ["resume-list", 0, -1, False],
                                  ["resume-list", 1, -1, False], ["elsewhere-list", -1, 0, False],
                                  ["elsewhere-list", -1, 1, False], ["elsewhere-list", -1, 2, False],
                                  ["agents-row", -1, -1, True], ["elsewhere-list", -1, 2, False]]
    assert seen["chain_none"] == [["first-prompt", -1, -1, False], ["elsewhere-list", -1, 0, False],
                                  ["elsewhere-list", -1, 1, False], ["elsewhere-list", -1, 2, False],
                                  ["agents-row", -1, -1, True], ["elsewhere-list", -1, 2, False],
                                  ["agents-row", -1, -1, True]]
    # Catches: ↵ with the field empty sending nothing, another folder, a start, or the choice not as shown; a panel
    # closed before the pane shows the view.
    assert seen["empty"] == [[{"folder": GARDEN, "model": "opus", "effort": "high"}], "agents"]
    assert seen["screen"] is True                                            # the view's stand-in, in the pane
    # Catches: a start pressed over the view closing the panel at once (the pane shows `agents`, not the launch).
    assert seen["start"] == [["start"], "launch"]


async def just_opened(person, _app) -> dict:
    """Both sections drawn, the panel just opened at 1440×900, then at 1280×720: the row inside the panel's box, and a
    real press at its centre."""
    page, seen = person.page, {}                                             # the page; what was found
    await unfolded(person, WORKS)                                            # 1440×900, the garden's session selected
    await page.eval(SENT); await page.eval(CLOSED)                           # every command; every close
    for width, height in ((1440, 900), (1280, 720)):                         # the two boards
        await page.viewport(width, height)                                   # this one
        await open_panel(page, 3); await both_drawn(page); await page.eval(SCROLL.format(0))  # not scrolled
        seen[f"{width}"] = [await page.eval(INSIDE), await press_centre(person)]  # in sight; pressed
        if await page.eval(f"!{HIDDEN}"):                                    # the press reached nothing
            await person.key("Escape"); await until(page, HIDDEN)            # closed for the next board
    return seen


def test_the_row_is_in_sight_when_the_panel_just_opened(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("agents_row", "elsewhere"), just_opened)  # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: the row below the panel's fold with both sections drawn (nothing says it is there), or a press at its
    # centre that does not reach it.
    for width in ("1440", "1280"):                                           # each board
        assert seen[width][0][0] is True, (width, seen[width])               # wholly inside the panel's box
        assert seen[width][1] == [{"folder": GARDEN}], (width, seen[width])  # the press sent it
    assert seen["1440"][0][4] == 0 and seen["1280"][0][4] == 0               # with the panel not scrolled


async def held(person, _app) -> dict:
    """Both sections drawn at 1280×720: the keys' chain, each chosen row above the held block; scrolled to the end,
    the row under «elsewhere»; scrolled to the top, the block opaque over what scrolls under it, and a press there."""
    page, seen = person.page, {}                                             # the page; what was found
    await unfolded(person, WORKS)                                            # the garden's session selected
    await page.viewport(1280, 720)                                           # the smaller board
    await page.eval(SENT); await page.eval(CLOSED)                           # every command; every close
    await open_panel(page, 3); await both_drawn(page)                        # the panel
    await typed(person, "~/garden", 2)                                       # the field chosen: the keys' chain
    seen["keys"] = []                                                        # step by step
    for _ in range(7):                                                       # prompt, 2 + 3 rows, the row
        await person.key("ArrowDown"); await settle(0.3)                     # pressed, scrolled, drawn
        seen["keys"].append([*(await page.eval(WHERE)), *(await page.eval(HELD))])  # where; above the block
    seen["row_in_sight"] = (await page.eval(INSIDE))[0]                      # the last stop in sight
    await person.key("Escape"); await until(page, HIDDEN)                    # closed from the row
    await open_panel(page, 3); await both_drawn(page)                        # again
    await page.eval(SCROLL.format("document.getElementById('panel').scrollHeight")); await settle(0.3)  # to the end
    seen["end"] = await page.eval(LAST)                                      # the last row, the block
    await page.eval(SCROLL.format(0)); await settle(0.3)                     # to the top
    seen["cover"] = await page.eval(COVER)                                   # opaque, and what a press there hits
    await page.eval(TAKE)                                                    # nothing recorded before
    if seen["cover"][3] is not None:                                         # a row lies under the block
        await page.mouse(seen["cover"][3], seen["cover"][4]); await settle(1.0)  # a real press there
    seen["press"] = [n for n, _a in await page.eval(TAKE) if n in ("resume", "adopt", "agent-view")]
    return seen


def test_the_held_row_covers_what_scrolls_under_it_and_the_keys_stay_above_it(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("agents_row", "elsewhere"), held)    # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: a chain that no longer ends on the row, or a row the keys choose left under the held block.
    assert [step[:4] for step in seen["keys"]] == [
        ["first-prompt", -1, -1, False], ["resume-list", 0, -1, False], ["resume-list", 1, -1, False],
        ["elsewhere-list", -1, 0, False], ["elsewhere-list", -1, 1, False], ["elsewhere-list", -1, 2, False],
        ["agents-row", -1, -1, True]]
    assert [step[4] for step in seen["keys"][1:6]] == [True] * 5, seen["keys"]  # each chosen row above the block
    assert seen["row_in_sight"] is True                                      # and the row itself in sight
    # Catches: a block that covers «elsewhere»'s last row once the panel is scrolled to its end.
    assert seen["end"][0] <= seen["end"][1] and seen["end"][2] <= seen["end"][1], seen["end"]
    # Catches: a block one sees through, or a press on it that reaches a row scrolled under it.
    assert seen["cover"][0] == seen["cover"][1] and seen["cover"][0].startswith("rgb("), seen["cover"]
    assert seen["cover"][2] is True, seen["cover"]                           # the block is what is hit there
    assert "resume" not in seen["press"] and "adopt" not in seen["press"], seen["press"]


async def alone(person, _app) -> dict:
    """No session elsewhere: the end, the chain with and without a past conversation, a refusal, a folder typed, a
    mouse press on a table row."""
    page, seen = person.page, {}                                             # the page; what was found
    await unfolded(person, WORKS)                                            # the garden's session selected
    await page.eval(SENT); await page.eval(CLOSED)                           # every command; every close
    await open_panel(page, 0)                                                # the panel
    seen["end"] = await page.eval(END)                                       # its end
    await person.shot("agents-row-03-panel-end-alone")                      # the row under the start's block
    await typed(person, "~/garden", 2)                                       # two past conversations
    seen["chain_past"] = await walk(person, ["ArrowDown"] * 4 + ["ArrowUp"])  # prompt, 2 rows, the row; ↑
    await person.key("Escape"); await until(page, HIDDEN)                    # closed from the past conversations
    await open_panel(page, 0)                                                # again
    await page.eval(FIELD)                                                   # the field chosen, empty
    seen["chain_none"] = await walk(person, ["ArrowDown", "ArrowDown", "ArrowUp", "ArrowDown"])  # prompt, the row
    await person.key("Escape"); await until(page, HIDDEN)                    # closed from the row
    await open_panel(page, 0)                                                # again
    await page.eval(FIELD); await person.type(GONE)                          # a folder no pty opens in
    await walk(person, ["ArrowDown", "ArrowDown"])                           # the prompt, the row
    await page.eval(TAKE)                                                    # nothing recorded before
    await person.key("Enter")                                                # refused
    await until(page, f"{SAID}.startsWith('the agent view could not open')", 10.0)  # its words
    seen["refused"] = [await page.eval(SAID), await page.eval(HIDDEN),
                       [a for n, a in await page.eval(TAKE) if n == "agent-view"]]
    await person.shot("agents-row-04-refused")                               # the words in the row's block
    await person.key("Escape"); await until(page, HIDDEN)                    # closed
    await open_panel(page, 0)                                                # again
    await page.eval(FIELD); await person.type("~/plain")                     # a folder with no past conversation
    await choose(person, "sonnet", "low")                                    # what the rows show
    await walk(person, ["ArrowDown", "ArrowDown"])                           # the prompt, the row
    seen["typed"] = await pressed(person, lambda: person.key("Enter"))       # ↵ on the row
    await open_panel(page, 0)                                                # again, over the view
    await choose(person, "fable", "max")                                     # what the rows show
    await click(person, f".panel-new .folders .folder[data-path={json.dumps(BOOKS)}]")  # the books' row chosen
    seen["mouse"] = await pressed(person, lambda: click(person, "#panel .agents-row"))  # a press, over the open view
    return seen


def test_the_last_row_alone_its_folders_and_its_refusal(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("agents_row",), alone)               # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: a row missing with no section drawn above it, or drawn somewhere else than the panel's end.
    assert seen["end"][:3] == ["panel-agents", True, True]
    # Catches: ↓ from the past conversations' last row that stops there, or ↑ that goes past them.
    assert seen["chain_past"] == [["first-prompt", -1, -1, False], ["resume-list", 0, -1, False],
                                  ["resume-list", 1, -1, False], ["agents-row", -1, -1, True],
                                  ["resume-list", 1, -1, False]]
    # Catches: a row the prompt's ↓ cannot reach when no section is drawn, or ↑ that loses the keys.
    assert seen["chain_none"] == [["first-prompt", -1, -1, False], ["agents-row", -1, -1, True],
                                  ["first-prompt", -1, -1, False], ["agents-row", -1, -1, True]]
    # Catches: a refusal not said, said elsewhere, or the panel closed on it.
    assert seen["refused"] == [f"the agent view could not open in {GONE}: No such file or directory; nothing was "
                               "opened", False, [{"folder": GONE}]]
    # Catches: a typed folder not sent as typed (the panel's first folder instead), or the choice not as shown.
    assert seen["typed"] == [[{"folder": PLAIN, "model": "sonnet", "effort": "low"}], "agents"]
    # Catches: a mouse press that ignores the table's chosen row; a panel left open when the view is opened over an
    # open one (nothing pushed changes: the close rule is asked again at the answer).
    assert seen["mouse"] == [[{"folder": BOOKS, "model": "fable", "effort": "max"}], "agents"]
