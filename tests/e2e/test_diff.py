"""The Diff tab and the file pane in headless Chrome over the fake app's scene `diff`: the summary line,
the first group's index, a file's lines with their grounds and gutter (fetched only once unfolded), the
tab's counts, the second group opened on a click; a file opened in the pane by its head's control (an index
entry unfolds its file instead), a file of no diff shown as the table answers (`file`), the pane closed by
`×`. It starts no session; selecting a row attaches the fake app's `cat`.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_diff.py [--shots DIR]
"""
import asyncio                                                               # the browser and the app's process
import signal                                                                # the fake app's end
import sys                                                                   # this interpreter
from pathlib import Path                                                     # the repository, the evidence

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import CTRL                                               # modifier bits
from tests.e2e.person import AutoPerson                                      # headless Chrome on the page
from tests.e2e.test_window import click_row, until                           # a row's click; a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
REPO = Path(__file__).resolve().parents[2]                                   # the repository's root
TEXTS = "((sel) => [...document.querySelectorAll(sel)].map((e) => e.innerText.replace(/\\s+/g, ' ').trim()))"
ROLE = ("((name) => { const d = document.createElement('div'); d.style.color = `var(--${name})`; document.body.append(d); "
        "const c = getComputedStyle(d).color; d.remove(); return c; })")     # a role variable as the page draws it
SECTION = "[...document.querySelectorAll('.diff-file')].find((s) => s.dataset.path === {path!r})"  # one file
FIRST = ["docs/style.md +6,-1", "guide/__init__.py +1,-1", "guide/build.py +2,-3", "guide/old_menu.py deleted -41",
         "tests/test_build.py +9,-2", "guide/links.py +38", "tests/test_links.py +24"]  # the scene's first group


async def scene_app() -> "tuple[asyncio.subprocess.Process, str]":
    """Start `python -m tests.fakes.app --scene diff` and read the address it prints."""
    app = await asyncio.create_subprocess_exec(sys.executable, "-m", "tests.fakes.app", "--scene", "diff",
                                               cwd=str(REPO), stdout=asyncio.subprocess.PIPE)  # the guide's checkout
    line = (await asyncio.wait_for(app.stdout.readline(), 20)).decode()      # `ADDRESS http://127.0.0.1:<port>/<code>`
    assert line.startswith("ADDRESS http://127.0.0.1:"), line                # loopback, with a one-time code
    return app, line.split(" ", 1)[1].strip()                                # the process and its address


async def click(person, selector: str) -> None:
    """A real click in the middle of the first element `selector` names."""
    box = await person.page.eval(f"(() => {{ const r = document.querySelector({selector!r}).getBoundingClientRect(); "
                                 "return [r.left + r.width / 2, r.top + r.height / 2]; })()")  # its middle
    await (await person.front()).mouse(box[0], box[1])                       # pointer pressed and released


async def guide_diff(person) -> None:
    """The manager unfolded, the guide's session selected by a click, its Diff tab shown and drawn."""
    page = person.page                                                       # the page
    await page.viewport(1440, 900)                                           # the drawn window's size
    await person.key("q", CTRL)                                              # the reserved chord: the manager
    await until(page, "!document.getElementById('bar').hidden")              # unfolded
    await click_row(person, "0000000d")                                      # «write the api guide», in ~/guide
    await until(page, "!!document.querySelector('.tab-diff')")               # its tabs drawn (no tab is
                                                                             # drawn before a session is selected)
    await click(person, ".tab-diff")                                         # the Diff tab
    await until(page, "(r => r && r.counts && r.counts_seen)(window.__ade.state().rows.find((r) => r.key === '0000000d')) && document.querySelectorAll('.diff-head').length > 3"
                      " && document.querySelector('.diff-head').offsetHeight > 0", 30)  # drawn AND laid out: the heads
                                                                             # are drawn before their tab is shown, and
                                                                             # a control measured then is at (0, 0)


async def diff_tab(person) -> dict:
    """Select the guide's session, show the Diff tab, read what it draws; scroll a far file into view; open the
    second group. What was seen, as plain values."""
    seen, page = {}, person.page                                             # what the checks found; the page
    await guide_diff(person)                                                 # shown and drawn
    seen["tab"] = await page.eval("document.querySelector('.tab-diff').innerText.replace(/\\s+/g, ' ').trim()")
    seen["summary"] = await page.eval(f"{TEXTS}('.diff-summary')")           # the summary line
    seen["index"] = await page.eval(f"{TEXTS}('.diff-index .diff-entry')")   # the first group's index
    seen["gone"] = await page.eval("getComputedStyle(document.querySelector('.diff-entry .gone')).textDecorationLine")
    await click(person, ".diff-files .diff-head .path")                      # the first file unfolded
    await until(page, "document.querySelectorAll('.diff-file .dline').length > 3")  # its lines fetched
    seen["first_lines"] = await page.eval(f"{TEXTS}('.diff-file .dline')")   # every line drawn so far
    seen["grounds"] = await page.eval("[...document.querySelector('.diff-file').querySelectorAll('.dline')]"
                                      ".slice(0, 3).map((l) => getComputedStyle(l).backgroundColor)")  # the first three
    seen["gutter"] = await page.eval("getComputedStyle(document.querySelector('.dline .gutter')).color")
    seen["roles"] = {r: await page.eval(f"{ROLE}({r!r})") for r in ("diff-added", "diff-removed", "dim", "text")}
    links = SECTION.format(path="tests/test_links.py")                       # the last file, out of view
    seen["far_before"] = await page.eval(f"{links}.querySelectorAll('.dline').length")  # folded: not fetched
    entry = "[...document.querySelectorAll('.diff-index .diff-entry')].find((e) => e.title === 'tests/test_links.py')"
    await page.eval(f"({entry}.click(), 1)")                                 # its index entry: unfolded, in view
    seen["far_after"] = await until(page, f"{links}.querySelectorAll('.dline').length", 20)  # fetched once unfolded
    await person.shot("diff-01-tab")                                         # the evidence
    seen["other"] = await page.eval(f"{TEXTS}('.diff-other')")               # the second group, closed
    await page.eval("document.querySelector('.diff-other').click()")         # opened on this page
    await until(page, "document.querySelectorAll('.diff-index').length === 2")  # its index drawn
    seen["other_open"] = await page.eval(f"{TEXTS}('.diff-other')")          # its line now
    seen["second"] = await page.eval(f"{TEXTS}('.diff-other + .diff-index .diff-entry')")  # the others' index
    await person.shot("diff-02-other-changes")                               # the evidence
    return seen                                                              # for the assertions


async def file_pane(person) -> dict:
    """Open a changed file from the Diff tab by its head's control, read the pane; open a file of no diff (text mode)
    and read what the pane says beside what the table answers; close the pane with `×`."""
    seen, page = {}, person.page                                             # what the checks found; the page
    await guide_diff(person)                                                 # shown and drawn
    control = f"{SECTION.format(path='guide/build.py')}.querySelector('.diff-head .ctl')"  # the head's control
    box = await page.eval(f"(() => {{ const r = {control}.getBoundingClientRect(); return [r.left + r.width / 2, "
                          "r.top + r.height / 2]; })()")                     # its middle
    await (await person.front()).mouse(box[0], box[1])                       # a click on it
    await until(page, "!document.getElementById('filepane').hidden && document.querySelectorAll('.file-body .dline').length")
    seen["pane"] = await page.eval(f"{TEXTS}('.file-head .path, .file-body .dline')")  # the path, then the lines
    seen["box"] = await page.eval("[...['pane', 'handle-file', 'filepane']].map((id) => { const r = document"
                                  ".getElementById(id).getBoundingClientRect(); return [r.left, r.width]; })")
    seen["mode"] = await page.eval("window.__ade.state().panels.file")       # as the backend pushed it
    await person.shot("diff-03-file-pane")                                   # the evidence
    ask = ("fetch('command', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify("
           "{name: '%s', args: %s})}).then((r) => r.json())")                # the table, as the page's api sends
    await page.eval(ask % ("open-file", '{path: "guide/notes.txt"}'))        # a file the Diff tab does not list
    seen["text_answer"] = await page.eval(ask % ("file", '{session: "0000000d", path: "guide/notes.txt"}'))
    await until(page, "document.querySelector('.file-head .path').textContent === 'guide/notes.txt' && "
                      "!!document.querySelector('.file-body .problem, .file-body .dline')")
    seen["text_drawn"] = await page.eval(f"{TEXTS}('.file-body .problem, .file-body .dline')")
    await click(person, ".file-close")                                       # `×`
    await until(page, "document.getElementById('filepane').hidden")          # closed
    seen["closed"] = await page.eval("[window.__ade.state().view.file, document.getElementById('handle-file').hidden]")
    return seen                                                              # for the assertions


def run_scene(tmp_path, request, checks) -> dict:
    """Run `checks(person)` in headless Chrome on the scene `diff`; what it saw."""
    shots = request.config.getoption("--shots")                              # a person's folder, or the test's
    evidence = Path(shots).resolve() if shots else tmp_path / "evidence"     # where the screenshots land

    async def body():
        app, url = await scene_app()                                         # the guide's checkout
        person = AutoPerson(url, evidence, tmp_path / "chrome-profile")      # headless, its own profile
        try:
            await person.start()                                             # Chrome, then the page on the code
            assert await person.wait_ready()                                 # the first state drawn
            return await checks(person)                                      # the checks
        finally:
            await person.stop()                                              # Chrome ends
            app.send_signal(signal.SIGTERM)                                  # the fake app ends
            assert await asyncio.wait_for(app.wait(), 10) == 0               # cleanly
    return asyncio.run(body())                                               # one run


def test_file_pane_opened_and_closed(tmp_path, request):
    # Catches: a click on a head's control that opens nothing, a changed file shown as text (or its text as a diff), a pane
    # without its 16 px gutter, a «not built» or failed read drawn as an empty file, or `×` that leaves it open.
    seen = run_scene(tmp_path, request, file_pane)                           # one run
    assert seen["pane"] == ["guide/build.py", "14 import pathlib", "15 - def render(page):",
                            "16 - text = page.read_text()", "17 - html = markdown(text)",
                            "15 + def render(page: pathlib.Path) -> str:", "16 + html = markdown(page.read_text())",
                            "17 return wrap(html)"]                          # its diff, every line, no lead
    assert seen["mode"] == {"path": "guide/build.py", "mode": "diff", "note": None, "file_kind": "code"}  # a listed file: its diff
    (pane_x, pane_w), (gap_x, gap_w), (file_x, file_w) = seen["box"]         # the centre, the gutter, the file
    assert gap_w == 16 and gap_x == pane_x + pane_w and file_x == gap_x + 16 and file_w == 462  # 460 in its border
    answer = seen["text_answer"]                                             # what `file` answers (the tree's use case)
    expected = [answer["error"]] if not answer["ok"] else [f"{n} " + "".join(t for _c, t in line).strip()
                                                          for n, line in enumerate(answer["result"]["lines"], 1)]
    assert seen["text_drawn"] == [" ".join(e.split()) for e in expected]     # said or drawn as the table answers
    assert seen["closed"] == [None, True]                                    # closed, its gutter gone


def test_diff_tab_against_the_scene(tmp_path, request):
    """The facts of the Diff tab, with their values written out (the scene's made-up checkout)."""
    seen = run_scene(tmp_path, request, diff_tab)                            # one run
    role = seen["roles"]                                                     # the palette's colours, as drawn
    assert seen["tab"] == "Diff"                                             # seen here: the sums gone from the tab
    assert seen["summary"] == ["9 files · uncommitted, against HEAD on guide-links"]  # as pushed
    assert seen["index"] == FIRST and seen["gone"] == "line-through"         # git's order; the deleted one struck
    assert seen["first_lines"][:3] == ["1 # the style", "2 - def old_style_1(page):", "2 + def style_1(page):"]
    assert seen["grounds"] == ["rgba(0, 0, 0, 0)", role["diff-removed"], role["diff-added"]]  # context, out, in
    assert seen["gutter"] == role["dim"]                                     # the gutter is dim
    assert seen["far_before"] == 0 and seen["far_after"] == 24               # fetched only once unfolded
    assert seen["other"] == ["other changes in this folder (2 files)"]       # collapsed
    assert seen["other_open"] == ["other changes in this folder (2 files)"]  # opened
    assert seen["second"] == ["README.md +3", "assets/logo.png binary"]     # the others, named
