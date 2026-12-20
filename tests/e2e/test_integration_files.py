"""The Files tree and the Diff tab together in headless Chrome: the branch beside Files and its toggle; a session started
below its checkout, its tree and a click that opens the right file; a diff's lines in their syntax colours, the
count a cut left out, and the lines shown following an edit that keeps the counts. No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_integration_files.py [--shots DIR]
"""
import asyncio                                                               # the browser and the server
import json                                                                  # values written into page scripts
import signal                                                                # the fake app's end
from pathlib import Path                                                     # the evidence

import pytest                                                                # the `browser` marker

from aiohttp.test_utils import TestServer                                    # aiohttp's own in-process server
from ade import launcher                                                     # the real composition
from ade.adapters.git_reader import GitResult                                # an answer of git, changed by the case
from ade.api.access import new_code                                          # the window's one-time code
from ade.model.tree import MODIFIED, FsEvent                                 # an edit on disk
from tests.e2e.cdp import CTRL                                               # modifier bits
from tests.e2e.native_page import NOT_ABOVE                                  # a row not scrolled out above its list
from tests.e2e.person import AutoPerson                                      # headless Chrome on the page
from tests.e2e.test_settings import click, scene_app                         # a real click; the fake app
from tests.e2e.test_window import click_row, until                           # a row's click; a page condition
from tests.fakes.app import FIXTURE_HOME, fake_adapters                      # the fakes
from tests.fakes.scenes import diff, highlighter                             # the guide's checkout; the real classes
from tests.usecases.changes_rig import DIFF, STATUS, status, untracked       # C's lines, as it runs them

pytestmark = pytest.mark.browser                                             # collected only with --e2e
TREE = (f"[...document.querySelectorAll('#files .tree-line')].filter((e) => e.offsetParent && {NOT_ABOVE}(e))"
        ".map((e) => e.innerText.replace(/\\s+/g, ' ').trim())")             # the tree as drawn
HEAD = "document.querySelector('#files .section-head').innerText.replace(/\\s+/g, ' ').trim()"  # label, path, branch
PANE = "[...document.querySelectorAll('#filepane .dline')].map((e) => e.innerText)"  # the pane's lines
BUILD = "    html = markdown(page.read_text())"                              # a line of guide/build.py, as committed
COMMAND = ("fetch('command', {{method: 'POST', headers: {{'Content-Type': 'application/json'}}, "
           "body: JSON.stringify({{name: {!r}, args: {}}})}}).then((r) => r.json())")  # what a click would send


async def files_checks(person) -> dict:
    """The branch and its toggle on row 00000002; then row 00000003, started in `billing`."""
    seen, page = {}, person.page                                             # what was found; the page
    await page.viewport(1440, 900)                                           # the drawn window's size
    await person.key("q", CTRL)                                              # the manager
    await until(page, "!document.getElementById('bar').hidden")              # unfolded
    await click_row(person, "00000002")                                      # at the checkout's top
    seen["head"] = await until(page, f"(() => {{ const h = {HEAD}; return h.includes('↑') && h; }})()")
    await click(person, "#files .branch > span")                             # the branch's name hidden
    seen["hidden"] = await until(page, f"window.__ade.state().view.branch_shown === false && {HEAD}")
    seen["icon"] = await page.eval("!!document.querySelector('#files .branch .branch-icon')")  # its icon stays
    await click(person, "#files .branch"); await click(person, "#files .wt-name")  # shown again: the icon (all
                                                                             # the branch shows), the list's last row
    seen["shown"] = await until(page, f"window.__ade.state().view.branch_shown === true && {HEAD}")
    await click_row(person, "00000003")                                      # started in `billing`
    seen["below"] = await until(page, "(() => { const f = window.__ade.state().panels.files; return f && "
                                      f"f.root.endsWith('/billing') && f.listings[''] && {TREE}; }})()")
    await click(person, "#files .tree-line[data-path='config']")             # a folder of it
    await until(page, "!!document.querySelector('#files .tree-line[data-path=\"config/loader.py\"]')")
    await person.shot("integration-01-below-the-checkout")
    await click(person, "#files .tree-line[data-path='config/loader.py']")   # a file of it
    seen["opened"] = await until(page, "window.__ade.state().view.file")     # the path the commands take
    return seen                                                              # for the assertions


def test_the_branch_and_a_session_below_its_checkout(tmp_path, request):
    """`refactor/made-up ↑2` beside Files, hidden and shown; a tree rooted where the session started."""
    shots = request.config.getoption("--shots")                              # a person's folder, or the test's
    evidence = Path(shots).resolve() if shots else tmp_path / "evidence"     # where the screenshots land

    async def body():
        app, url = await scene_app("files", "files_sub")                     # the scenes
        person = AutoPerson(url, evidence, tmp_path / "chrome-profile")      # headless, its own profile
        try:
            await person.start()                                             # Chrome, then the page on the code
            assert await person.wait_ready()                                 # the first state drawn
            return await files_checks(person)                                # the checks
        finally:
            await person.stop()                                              # Chrome ends
            app.send_signal(signal.SIGTERM)                                  # the fake app ends
            assert await asyncio.wait_for(app.wait(), 10) == 0               # cleanly
    seen = asyncio.run(body())
    assert seen["head"] == "FILES ~/project-1 refactor/made-up ↑2"           # the branch and its ahead count
    assert seen["hidden"] == "FILES ~/project-1" and seen["icon"] is True    # hidden: only its icon
    assert seen["shown"] == "FILES ~/project-1 refactor/made-up ↑2"          # shown again
    assert seen["below"] == ["config M", "empty", "invoices"]          # billing's own, nothing above it
    assert seen["opened"] == "billing/config/loader.py"                      # the file in the checkout


async def served(root: Path):
    """The backend over the fakes with the scenes `diff` and `highlighter`, a 2,005-line untracked file in the guide,
    started and served in process; (backend, server)."""
    adapters = fake_adapters(root, home=FIXTURE_HOME)                        # the fakes, a clock that stands still
    diff.prepare(adapters, root)                                             # the look's rows; the guide's checkout
    highlighter.prepare(adapters, root)                                      # the real classes
    adapters.fs.add_file(f"{diff.GUIDE}/guide/gen.py", "".join(f"step_{n} = {n}\n" for n in range(2005)))
    whole = adapters.git.answers[STATUS]                                     # the checkout's status …
    adapters.git.answers[STATUS] = GitResult(0, whole.stdout + untracked(b"guide/gen.py") + b"\0", "", False)
    adapters.git.answers[(*STATUS, "--", ":(literal)guide/gen.py")] = GitResult(
        0, status(untracked(b"guide/gen.py"), branch=diff.BRANCH), "", False)  # … and of the file itself
    backend = launcher.build(adapters)                                       # the real wiring
    server = TestServer(backend.app, host="127.0.0.1")                       # a free port
    await server.start_server()                                              # serving
    backend.access.port = server.port                                        # the Host check can pass
    await launcher.start(backend)                                            # settings, view, one read of the list
    return backend, server                                                   # ready for a window


async def edit_keeping_counts(backend) -> None:
    """guide/build.py edited on one line that keeps its counts: git's lines change, the watcher sees the file."""
    key = (*DIFF, ":(literal)guide/build.py")                                # its diff line
    was = backend.adapters.git.answers[key].stdout                           # as committed
    backend.adapters.git.answers[key] = GitResult(0, was.replace(b"markdown(page", b"render(page"), "", False)
    backend.adapters.watch.push(FsEvent(MODIFIED, f"{diff.GUIDE}/guide/build.py"))  # one batch


async def diff_checks(person, backend) -> dict:
    """The pane's lines in their colours; the cut's count; the lines following an edit that keeps the counts."""
    seen, page = {}, person.page                                             # what was found; the page
    await page.viewport(1440, 900)                                           # the drawn window's size
    await page.eval(COMMAND.format("select", '{session: "0000000d", now: true}'))  # the guide's session
    await backend.sessions.poll_once()                                       # the follow rule (the clock stands still)
    await until(page, "(() => { const d = window.__ade.state().panels.diff; return d && d.first.length; })()")
    await page.eval(COMMAND.format("open-file", json.dumps({"path": "guide/build.py"})))  # a changed file
    seen["lines"] = await until(page, f"(() => {{ const l = {PANE}; return l.length === 7 && l; }})()")
    seen["keyword"] = await page.eval("[...document.querySelectorAll('#filepane .syn-keyword')].map((e) => e.innerText)")
    await person.shot("integration-02-diff-coloured")
    await edit_keeping_counts(backend)                                       # the counts stay +2,-3
    seen["followed"] = await until(page, f"(() => {{ const l = {PANE}; return l.some((t) => t.includes('render(page"
                                         f".read_text')) && l; }})()")       # fetched again
    await page.eval(COMMAND.format("open-file", json.dumps({"path": "guide/gen.py"})))  # an untracked long file
    seen["more"] = await until(page, "(() => { const m = document.querySelector('#filepane .diff-more'); "
                                     "return m && m.innerText; })()")        # the cut said with its count
    return seen                                                              # for the assertions


def test_diff_lines_coloured_cut_and_following_an_edit(tmp_path, request):
    """C's CC1, CC2 and CC4 on the page."""
    shots = request.config.getoption("--shots")                              # a person's folder, or the test's
    evidence = Path(shots).resolve() if shots else tmp_path / "evidence"     # where the screenshots land

    async def body():
        backend, server = await served(tmp_path / "app")                     # in process
        code = new_code(backend.access, backend.adapters.clock.monotonic())  # the window's address
        person = AutoPerson(f"http://127.0.0.1:{server.port}/{code}", evidence, tmp_path / "chrome-profile")
        try:
            await person.start()                                             # Chrome, then the page on the code
            assert await person.wait_ready()                                 # the first state drawn
            return await diff_checks(person, backend)                        # the checks
        finally:
            await person.stop()                                              # Chrome ends
            await launcher.stop(backend)                                     # the poll and the pty
            await server.close()                                             # the server ends
    seen = asyncio.run(body())
    assert BUILD.strip() in " ".join(seen["lines"])                          # the committed line first
    assert "def" in seen["keyword"] and "import" in seen["keyword"]          # the keywords in their colour
    assert not any("markdown(page.read_text" in t for t in seen["followed"])  # the old line gone from the pane
    assert seen["more"] == "… 5 more lines"                                  # 2,005 lines, 2,000 shown
