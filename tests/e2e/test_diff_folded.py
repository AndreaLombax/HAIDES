"""The Diff tab folded by file in headless Chrome, over the backend built
in process on the fakes with the scene `diff_many` (the guide's checkout: twelve files of its session, one of them 450
lines long, and two others). Every head folded at first and nothing fetched; a click, ↵ or Space on a head unfolds or
folds it through `diff-unfold`, the key map left out; an unfolded file's lines fetched once and drawn 200 at a
time with `… n more lines`; an index entry unfolds its file with its head in view; the head's control opens the file
beside the session and folds nothing; the unfolded files back after another session and after a reload; the
second group's line as before, its files heads once it is opened; a new panel reads again only the unfolded files
in view, none while the tab is hidden; a refused press drawn again from the state; the head an index entry
brought to the top kept there after the last answer. No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_diff_folded.py [--shots DIR]
"""
import asyncio                                                               # the browser and the server
import json                                                                  # values written into page scripts
from pathlib import Path                                                     # the evidence

import pytest                                                                # the `browser` marker

from aiohttp.test_utils import TestServer                                    # aiohttp's own in-process server
from ade import launcher                                                     # the real composition
from ade.api.access import new_code                                          # the window's one-time code
from ade.model.tree import MODIFIED, FsEvent                                 # an edit on disk
from tests.e2e.person import AutoPerson                                      # headless Chrome on the page
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.app import FIXTURE_HOME, fake_adapters                      # the fakes
from tests.fakes.scenes import diff, diff_many                               # the guide's checkout, grown

pytestmark = pytest.mark.browser                                             # collected only with --e2e
GUIDE = "0000000d"                                                           # «write the api guide», in ~/guide
LONG, LINKS, MENU, PAGES = diff_many.LONG, "guide/links.py", "guide/menu.py", "tests/test_pages.py"  # four of its files
COMMAND = ("fetch('command', {{method: 'POST', headers: {{'Content-Type': 'application/json'}}, "
           "body: JSON.stringify({{name: {!r}, args: {}}})}}).then((r) => r.json())")  # one command, as the page sends
RECORD = """(() => { if (window.__sent) return 1; window.__sent = []; window.__held = []; window.__hold = false;
  window.__refuse = null; const f = window.fetch;
  window.fetch = (url, opts) => { let b = null; try { b = JSON.parse((opts && opts.body) || 'null'); } catch (e) {}
    if (b && b.name) window.__sent.push([b.name, (b.args || {}).path || null]);
    if (b && b.name === window.__refuse) return Promise.resolve(new Response(JSON.stringify(
      {ok: false, error: 'made-up refusal'}), {headers: {'Content-Type': 'application/json'}}));
    if (b && b.name === 'file-diff' && window.__hold) return new Promise((go) => window.__held.push(() => go(f(url, opts))));
    return f(url, opts); };
  window.__release = () => { window.__hold = false; const held = window.__held.splice(0); held.forEach((go) => go());
    return held.length; };
  return 1; })()"""                                                          # every command sent; answers held or refused
CLEAR = "(window.__sent.length = 0, 1)"                                      # nothing sent from now on
SENT = "window.__sent.map(([n, p]) => p === null ? n : `${n} ${p}`)"         # what was sent since, with its path
FETCHED = "window.__sent.filter(([n]) => n === 'file-diff').map(([n, p]) => p)"  # the lines read since, by path
SECTION = "[...document.querySelectorAll('#diff-tab .diff-file')].find((s) => s.dataset.path === {!r})"  # a file
OPEN = "[...document.querySelectorAll('#diff-tab .diff-file.unfolded')].map((s) => s.dataset.path)"  # drawn open
HEADS = ("[...document.querySelectorAll('#diff-tab .diff-files .diff-head')].map((h) => [h.innerText.replace(/\\s+/g, ' ')"
         ".trim(), h.getAttribute('aria-expanded')])")                       # each head as drawn, open or not
UNFOLDED = "window.__ade.state().view.unfolded"                              # as pushed
OFFSET = ("(s => Math.round(s.querySelector('.diff-head').getBoundingClientRect().top - "
          "document.querySelector('#diff-tab .diff-scroll').getBoundingClientRect().top) + 0)({})")  # a head's place
# (`+ 0`: a `-0` would come back as no value at all through the protocol)


def shown(path: str) -> str:
    """A page expression: [the lines a file shows, its `… n more lines` or null]."""
    section = SECTION.format(path)                                           # its section
    return f"(s => [s.querySelectorAll('.dline').length, (s.querySelector('.diff-page') || {{}}).textContent || null])({section})"


async def served(root: Path):
    """The backend over the fakes with the scene `diff_many`, started and served in process; (backend, server)."""
    adapters = fake_adapters(root, home=FIXTURE_HOME)                        # the fakes, a clock that stands still
    diff_many.prepare(adapters, root)                                        # the look's rows; the guide, grown
    backend = launcher.build(adapters)                                       # the real wiring
    server = TestServer(backend.app, host="127.0.0.1")                       # a free port
    await server.start_server()                                              # serving
    backend.access.port = server.port                                        # the Host check can pass
    await launcher.start(backend)                                            # settings, view, one read of the list
    return backend, server                                                   # ready for a window


def run(tmp_path, request, checks) -> dict:
    """Run `checks(person, backend)` in headless Chrome on the backend in process; what it saw."""
    shots = request.config.getoption("--shots")                              # a person's folder, or the test's
    evidence = Path(shots).resolve() if shots else tmp_path / "evidence"     # where the screenshots land

    async def body():
        backend, server = await served(tmp_path / "app")                     # in process
        code = new_code(backend.access, backend.adapters.clock.monotonic())  # the window's address
        person = AutoPerson(f"http://127.0.0.1:{server.port}/{code}", evidence, tmp_path / "chrome-profile")
        try:
            await person.start()                                             # Chrome, then the page on the code
            assert await person.wait_ready()                                 # the first state drawn
            return await checks(person, backend)                             # the checks
        finally:
            await person.stop()                                              # Chrome ends
            await launcher.stop(backend)                                     # the poll and the pty
            await server.close()                                             # the server ends
    return asyncio.run(body())                                               # one run


async def select(page, backend, key: str) -> None:
    """Select a row as a page does, and let the backend follow it (the clock stands still)."""
    await page.eval(COMMAND.format("select", json.dumps({"session": key})))  # the shared selection
    await backend.sessions.poll_once()                                       # the follow rule


async def guide(person, backend, heads: int = 12) -> None:
    """Every command recorded; the guide selected, its Diff tab shown with its heads (twelve in `diff_many`)."""
    page = person.page                                                       # the page
    await page.viewport(1440, 900)                                           # the drawn window's size
    await page.eval(RECORD)                                                  # from now on
    await select(page, backend, GUIDE)                                       # the guide
    await page.eval(COMMAND.format("tab", '{tab: "diff"}'))                  # its Diff tab
    await until(page, f"document.querySelectorAll('#diff-tab .diff-files .diff-head').length === {heads}", 20)


async def press(person, selector: str, page=None) -> None:
    """A real click in the middle of the element `selector` (a page expression) names, brought into view first."""
    page = page or person.page                                               # page 1 by default
    box = await page.eval(f"(e => {{ e.scrollIntoView({{block: 'nearest'}}); const r = e.getBoundingClientRect(); "
                          f"return [r.left + r.width / 2, r.top + r.height / 2]; }})({selector})")  # where it is drawn
    await (await person.front(page)).mouse(box[0], box[1])                   # pressed and released


def head(path: str) -> str:
    """A page expression: a file's head (its path, not its control, is pressed)."""
    return f"({SECTION.format(path)}).querySelector('.diff-head .path')"     # the path's span


async def to_top(page) -> None:
    """The column scrolled to its top by the page (not by the person)."""
    await page.eval("(document.querySelector('#diff-tab .diff-scroll').scrollTop = 0, 1)")  # at the top


async def heads_checks(person, backend) -> dict:
    """Folded at first; a click; the pages of a long file; ↵ and Space; the head's control; an index entry; the second
    group; another session and back; a reload. What was seen, as plain values."""
    seen, page = {}, person.page                                             # what the checks found; the page
    await guide(person, backend)                                             # shown
    seen["first"] = await page.eval(f"[{HEADS}, document.querySelectorAll('#diff-tab .dline').length, {SENT}]")
    await person.shot("diff-folded-01-all-folded")                           # the evidence
    await page.eval(CLEAR)                                                   # a click on the long file's head
    await press(person, head(LONG))                                          # unfolded
    seen["click"] = await until(page, f"(([n, more]) => n === 200 && [n, more, {UNFOLDED}, {OPEN}, {SENT}])({shown(LONG)})")
    await person.shot("diff-folded-02-long-unfolded")                        # the evidence
    for name in ("more_1", "more_2"):                                        # 200 more, twice
        before = (await page.eval(shown(LONG)))[0]                           # lines shown now
        await press(person, f"({SECTION.format(LONG)}).querySelector('.diff-page')")  # the control
        seen[name] = await until(page, f"(([n, more]) => n > {before} && [n, more])({shown(LONG)})")
    await to_top(page)                                                       # ↵ and Space on a focused head
    await page.eval(f"(({SECTION.format(MENU)}).querySelector('.diff-head').focus(), 1)")  # as Shift+Tab leaves it
    await page.eval(CLEAR)                                                   # from here
    await person.key("Enter")                                                # unfolded
    seen["enter"] = await until(page, f"{UNFOLDED}.includes({MENU!r}) && [{SENT}, document.activeElement === "
                                      f"({SECTION.format(MENU)}).querySelector('.diff-head'), {OPEN}]")
    await page.eval(CLEAR)                                                   # Space: folded again
    await (await person.front()).key(" ", 0, " ")                            # the space bar
    seen["space"] = await until(page, f"!{UNFOLDED}.includes({MENU!r}) && [{SENT}, document.activeElement === "
                                      f"({SECTION.format(MENU)}).querySelector('.diff-head'), {OPEN}]")
    await control_and_index(person, seen)                                    # the head's control; an index entry
    await second_and_back(person, backend, seen)                             # the second group; another session; a reload
    return seen                                                              # for the assertions


async def control_and_index(person, seen: dict) -> None:
    """The head's control opens the file beside the session and folds nothing; an index entry unfolds its file."""
    page = person.page                                                       # the page
    await to_top(page)                                                       # the column's top
    before = await page.eval(UNFOLDED)                                       # the view's list
    await page.eval(CLEAR)                                                   # the control of guide/build.py
    await press(person, f"({SECTION.format('guide/build.py')}).querySelector('.diff-head .ctl')")
    seen["control"] = await until(page, f"window.__ade.state().view.file === 'guide/build.py' && [{SENT}, {UNFOLDED}, "
                                        f"{json.dumps(before)}, {OPEN}]")    # opened beside the session
    await person.shot("diff-folded-03-control-opened")                       # the evidence
    await press(person, "document.querySelector('.file-close')")             # `×`
    await until(page, "document.getElementById('filepane').hidden")          # closed
    await to_top(page)                                                       # the index at the top
    await page.eval(CLEAR)                                                   # the last file's index entry
    entry = f"[...document.querySelectorAll('#diff-tab .diff-entry')].find((e) => e.title === {PAGES!r})"
    await press(person, entry)                                               # unfolded, brought into view
    seen["index"] = await until(page, f"(([n]) => n === 8 && (s => {{ const r = s.querySelector('.diff-head')"
                                      f".getBoundingClientRect(), c = document.querySelector('#diff-tab .diff-scroll')"
                                      f".getBoundingClientRect(); return [r.top >= c.top && r.bottom <= c.bottom, "
                                      f"{UNFOLDED}, {SENT}]; }})({SECTION.format(PAGES)}))({shown(PAGES)})")


async def second_and_back(person, backend, seen: dict) -> None:
    """The second group opened, one of its heads unfolded; another session selected and this one again; a reload."""
    page = person.page                                                       # the page
    await page.eval("(document.querySelector('#diff-tab .diff-other').click(), 1)")  # opened on this page
    await until(page, "document.querySelectorAll('#diff-tab .diff-index').length === 2")  # its index drawn
    seen["second"] = await page.eval("[...document.querySelectorAll('.diff-other ~ .diff-files .diff-head')]"
                                     ".map((h) => [h.title, h.getAttribute('aria-expanded')])")  # its heads, folded
    await press(person, head("README.md"))                                   # one unfolded
    seen["second_open"] = await until(page, f"(([n]) => n === 5 && {UNFOLDED})({shown('README.md')})")
    await select(page, backend, "0000000c")                                  # another session
    seen["other"] = await until(page, f"window.__ade.state().view.selected === '0000000c' && [{UNFOLDED}]")
    await select(page, backend, GUIDE)                                       # this one again
    seen["back"] = await until(page, f"document.querySelectorAll('#diff-tab .diff-files .diff-head').length === 12 && "
                                     f"{OPEN}.length === 2 && [{UNFOLDED}, {OPEN}]")  # its heads, its folds (the
                                                                             # second group's line closed again)
    again = await person.chrome.new_page(await page.eval("location.href"), 1440, 900)  # a reload
    assert await person.wait_ready(page=again)                               # drawn
    seen["reload"] = await until(again, f"document.querySelectorAll('#diff-tab .diff-files .diff-head').length === 12 "
                                        f"&& {OPEN}.length === 2 && {OPEN}")  # the same folds
    await person.shot("diff-folded-04-after-reload", page=again)             # the evidence


def test_heads_folded_at_first_unfolded_paged_and_kept(tmp_path, request):
    """The heads' checks, each with its values written out (the scene's made-up checkout)."""
    seen = run(tmp_path, request, heads_checks)                              # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    heads, lines, sent = seen["first"]                                       # at first
    # Catches: a file whose lines are drawn, or fetched, before anyone unfolds it (today's tab of every line).
    assert [h[1] for h in heads] == ["false"] * 12 and lines == 0 and "file-diff" not in " ".join(sent)
    assert heads[0][0] == "docs/style.md +6,-1" and heads[7][0] == "guide/long.py +450"  # mark, path, counts
    # Catches: a click that unfolds nothing, fetches twice, or draws all 450 lines at once.
    assert seen["click"] == [200, "… 250 more lines", [LONG], [LONG], ["diff-unfold guide/long.py", "file-diff guide/long.py"]]
    assert seen["more_1"] == [400, "… 50 more lines"] and seen["more_2"] == [450, None]  # 200 more, then the rest
    # Catches: ↵ also typing in the session or opening it (`select`), a second command, or the focus leaving.
    enter_sent, enter_focus, enter_open = seen["enter"]                      # after ↵
    assert enter_sent.count(f"diff-unfold {MENU}") == 1 and not any(s.startswith("select") for s in enter_sent)
    assert enter_focus is True and MENU in enter_open                        # the focus stays; drawn open
    space_sent, space_focus, space_open = seen["space"]                      # after Space
    assert space_sent == [f"diff-unfold {MENU}"] and space_focus is True and MENU not in space_open
    # Catches: the head's control also folding or unfolding its head.
    control_sent, after, before, control_open = seen["control"]              # after the control's click
    assert "open-file guide/build.py" in control_sent and not any(s.startswith("diff-unfold") for s in control_sent)
    assert after == before == [LONG] and "guide/build.py" not in control_open  # the list unchanged
    # Catches: an index entry that opens the file pane instead, or unfolds a file left out of view.
    assert seen["index"] == [True, [LONG, PAGES], [f"diff-unfold {PAGES}", f"file-diff {PAGES}"]]
    # Catches: the second group's files drawn with their lines, or not as heads.
    assert seen["second"] == [["README.md", "false"], ["assets/logo.png", "false"]]
    assert seen["second_open"] == ["README.md", LONG, PAGES]                 # sorted, as pushed
    # Catches: one session's unfolded files shown in another's tab, or lost on the way back, or after a reload.
    assert seen["other"] == [[]] and seen["back"] == [["README.md", LONG, PAGES], [LONG, PAGES]]
    assert seen["reload"] == [LONG, PAGES]                                   # the same files, in the column's order


async def panel_checks(person, backend) -> dict:
    """A new panel in view and hidden; a refused press; the head an index entry brought to the top, kept there."""
    seen, page = {}, person.page                                             # what the checks found; the page
    await guide(person, backend)                                             # shown
    for path in (LONG, PAGES):                                               # two files unfolded, one far below
        await page.eval(COMMAND.format("diff-unfold", json.dumps({"path": path, "unfolded": True})))
    await to_top(page)                                                       # the long file in view, PAGES not
    await until(page, f"(([n]) => n === 200)({shown(LONG)})")                # its lines drawn
    await page.eval(CLEAR)                                                   # a new panel, the tab shown
    await grow(backend, LONG, 451)                                           # one line more: new counts
    seen["in_view"] = await until(page, f"(([n, more]) => more === '… 251 more lines' && {FETCHED})({shown(LONG)})")
    await page.eval(COMMAND.format("tab", '{tab: "session"}'))               # the tab hidden
    await page.eval(CLEAR)                                                   # a new panel, the tab hidden
    await grow(backend, LONG, 452)                                           # one more line
    seen["hidden"] = await until(page, f"window.__ade.state().panels.diff.first.find((f) => f.path === {LONG!r})"
                                       f".counts.added === 452 && [{FETCHED}]")  # pushed, drawn
    await page.eval(COMMAND.format("tab", '{tab: "diff"}'))                  # shown again
    seen["shown_again"] = await until(page, f"(([n, more]) => more === '… 252 more lines' && {FETCHED})({shown(LONG)})")
    await refusal(person, seen)                                              # a refused press
    await kept_on_its_head(person, backend, seen)                            # the column's place
    return seen                                                              # for the assertions


async def grow(backend, path: str, count: int) -> None:
    """The session wrote `path` again, `count` lines long; the watcher sees it."""
    backend.adapters.fs.add_file(f"{diff.GUIDE}/{path}", "".join(f"step_{n} = {n}\n" for n in range(count)))
    backend.adapters.watch.push(FsEvent(MODIFIED, f"{diff.GUIDE}/{path}"))  # one batch


async def refusal(person, seen: dict) -> None:
    """A press the table refuses: said, and the head drawn folded again from the state."""
    page = person.page                                                       # the page
    await to_top(page)                                                       # the first file in view
    await page.eval("(window.__refuse = 'diff-unfold', 1)")                  # the next press refused
    await press(person, head("docs/style.md"))                               # pressed
    seen["refused"] = await until(page, "(t => t && t.includes('made-up refusal') && t)(document.querySelector("
                                        f"'#keymenu .said').textContent) && [document.querySelector('#keymenu .said')"
                                        f".textContent, {OPEN}, {UNFOLDED}]")  # said, folded again
    await page.eval("(window.__refuse = null, 1)")                           # the table answers again


async def kept_on_its_head(person, backend, seen: dict) -> None:
    """guide/links.py unfolded at the top; its lines grow in a new panel while their answer is held; the long file's
    index entry pressed meanwhile; then every answer arrives: the long file's head stays at the column's top."""
    page = person.page                                                       # the page
    for path in (LONG, PAGES):                                               # folded again
        await page.eval(COMMAND.format("diff-unfold", json.dumps({"path": path, "unfolded": False})))
    await until(page, f"{OPEN}.length === 0")                                # nothing open
    await to_top(page)                                                       # the column's top
    await press(person, head(LINKS))                                         # unfolded, above the long file
    await until(page, f"(([n]) => n === 38)({shown(LINKS)})")                # its lines
    await page.eval("(window.__hold = true, 1)")                              # every `file-diff` answer held
    await grow(backend, LINKS, 98)                                           # sixty lines more, in a new panel
    await until(page, "window.__held.length === 1")                          # its read asked, held
    entry = f"[...document.querySelectorAll('#diff-tab .diff-entry')].find((e) => e.title === {LONG!r})"
    await press(person, entry)                                               # the long file brought to the top
    await until(page, f"{UNFOLDED}.includes({LONG!r})")                      # unfolded
    seen["pinned_before"] = await page.eval(OFFSET.format(SECTION.format(LONG)))  # its head's place
    backend.adapters.fs.add_file(f"{diff.GUIDE}/{LONG}", "".join(f"fresh_{n} = {n}\n" for n in range(452)))  # the same
    # count (no new panel), new words: its next answer is told from the lines drawn before it
    await page.eval("window.__release()")                                    # the answers come
    fresh = f"(s => (s.querySelector('.dline') || {{}}).textContent || '')({SECTION.format(LONG)}).includes('fresh_0')"
    await until(page, f"(([a]) => a === 98 && {fresh} && window.__held.length === 0)({shown(LINKS)})")  # the last
    seen["pinned_after"] = await page.eval(OFFSET.format(SECTION.format(LONG)))  # after the last answer
    await person.shot("diff-folded-05-kept-on-its-head")                     # the evidence


def test_new_panel_refusal_and_the_column_kept_on_its_head(tmp_path, request):
    """The checks of a new panel, a refusal and the column's place, with their values written out."""
    seen = run(tmp_path, request, panel_checks)                              # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: a new panel reading every unfolded file again, in view or not.
    assert seen["in_view"] == [LONG]                                         # the long file only, not PAGES
    # Catches: lines read while the tab is hidden; or never read again once it is shown.
    assert seen["hidden"] == [[]] and seen["shown_again"] == [LONG]
    # Catches: a refused press left drawn open, or not said.
    said, drawn_open, pushed = seen["refused"]                               # after the refusal
    assert said == "diff-unfold: made-up refusal" and "docs/style.md" not in drawn_open + pushed
    # Catches: the column jumping when a file above the head an index entry brought to the top grows.
    assert abs(seen["pinned_before"]) <= 1 and abs(seen["pinned_after"]) <= 1
