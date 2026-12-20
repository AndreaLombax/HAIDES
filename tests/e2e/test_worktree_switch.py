"""The worktree switch in the window, headless Chrome on the fake app with the scene
`worktrees` (three worktrees: the session's own, one beside it, an agent's detached), real mouse and key events: the
Files head's branch icon carries its dot, a press on it opens the list under the head (one `worktrees` sent), a row
picked by the pointer or by ↑ ↓ ↵ sends one `worktree` and the tree, the head and the Diff tab's summary follow; while
the list is open no key of the key map runs; Esc and a press outside close it, the focus back where it was; the
branch's name keeps its own click, and the list's last row shows it again. With one worktree (`--scene files`) and
outside a repository (no scene) the head has no dot and a click on the folder does nothing.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_worktree_switch.py [--shots DIR]
"""
import asyncio                                                               # the browser and the app's process
import json                                                                  # values written into page scripts
import signal                                                                # the fake app's end
import sys                                                                   # this interpreter
from pathlib import Path                                                     # the repository, the evidence

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import CTRL                                               # the reserved chord's modifier
from tests.e2e.pane_page import SENT                                         # every command the page sends
from tests.e2e.person import AutoPerson                                      # headless Chrome on the page
from tests.e2e.test_window import click_row, until                           # a row's click; a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
REPO = Path(__file__).resolve().parents[2]                                   # the repository's root
OWN, SIDE = "/home/user/project-1", "/home/user/project-1-side"              # the scene's worktrees
AGENT = "/home/user/project-1/.claude/worktrees/agent-1"                     # the agent's, detached
HEAD = ("(() => { const h = document.querySelector('#files .section-head'); return h ? h.innerText"
        ".replace(/\\s+/g, ' ').trim() : null; })()")                        # label, folder, word, mark, branch
LIST = """(() => { const box = document.querySelector('#files .wt-list');
  const rows = box ? [...box.querySelectorAll('.wt-row')] : [];
  return {open: !!box && !box.hidden, focus: !!box && box.contains(document.activeElement),
          rows: rows.map((e) => [e.querySelector('.wt-folder').title, ...[...e.children].slice(1).map((c) => c.innerText)]),
          cut: rows.map((e) => { const f = e.querySelector('.wt-folder'); return f.innerText === f.title || f.innerText.includes('…'); }),
          on: rows.map((e) => e.classList.contains('on'))};
})()"""                                                                      # the list as drawn
MARK = "(d => !!d && !d.hasAttribute('hidden'))(document.querySelector('#files .branch-icon .opener-dot'))"  # the
                                                                             # dot on the branch's icon (other
                                                                             # worktrees exist)
ROOT = "window.__ade.state().panels.files && window.__ade.state().panels.files.root"  # the folder Files shows


async def scene_app(*scene: str) -> "tuple[asyncio.subprocess.Process, str]":
    """Start `python -m tests.fakes.app [--scene <name>]` and read the address it prints."""
    args = [a for name in scene for a in ("--scene", name)]                 # none: the default fixture alone
    app = await asyncio.create_subprocess_exec(sys.executable, "-m", "tests.fakes.app", *args, cwd=str(REPO),
                                               stdout=asyncio.subprocess.PIPE)  # the scene
    line = (await asyncio.wait_for(app.stdout.readline(), 20)).decode()      # `ADDRESS http://127.0.0.1:<port>/<code>`
    assert line.startswith("ADDRESS http://127.0.0.1:"), line                # loopback, with a one-time code
    return app, line.split(" ", 1)[1].strip()                                # the process and its address


async def click(person, selector: str) -> None:
    """A real click in the middle of the first element `selector` names."""
    box = await person.page.eval(f"(() => {{ const r = document.querySelector({json.dumps(selector)})"
                                 ".getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()")
    await (await person.front()).mouse(box[0], box[1])                       # pressed and released


async def sent(page) -> list:
    """The commands sent since the last call, by name; the record emptied."""
    return await page.eval("(() => { const s = window.__sent.slice(); window.__sent.length = 0; return s; })()")


async def opened(person, listed: bool = True) -> None:
    """The bar unfolded, row 00000002 selected, its Files drawn (its tree listed, unless `listed` is False: a folder
    that is not on the fake disk lists nothing); every command recorded from then on."""
    page = person.page                                                       # the page
    await page.viewport(1440, 900)                                           # the drawn window's size
    await person.key("q", CTRL)                                              # the manager
    await until(page, "!document.getElementById('bar').hidden")              # unfolded
    await click_row(person, "00000002")                                      # a row of the repository
    await until(page, "(() => { const f = window.__ade.state().panels.files; return f && !document.getElementById("
                      f"'files').hidden && (!{json.dumps(listed)} || (f.listings[''] && "
                      "document.querySelectorAll('#files .tree-line').length > 0)); })()")  # drawn (and listed)
    await page.eval(SENT)                                                    # every command, from here
    await sent(page)                                                         # none so far


async def pointer_checks(person) -> dict:
    """The mark, the list opened by a click (one `worktrees`), a row picked by a click (one `worktree`): the tree,
    the head and the Diff tab's summary follow; the branch's own click still hides its name."""
    seen, page = {}, person.page                                             # what was found; the page
    await opened(person)                                                     # row 00000002, its own worktree
    seen["mark"], seen["head"] = await until(page, MARK), await page.eval(HEAD)  # the icon's dot
    seen["summary"] = await page.eval("document.querySelector('#diff-tab .diff-summary').innerText")  # its own
    await click(person, "#files .branch-icon")                               # the branch's icon pressed
    seen["list"] = await until(page, f"(() => {{ const l = {LIST}; return l.open && l.rows.length === 3 && l; }})()")
    await asyncio.sleep(0.5)                                                 # anything else sent would be by now
    seen["opening"] = await sent(page)                                       # one read of the list
    await person.shot("wt-01-list-open")
    await click(person, f"#files .wt-row[data-folder={json.dumps(SIDE)}]")    # the side worktree
    seen["root"] = await until(page, f"{ROOT} === {json.dumps(SIDE)} && {ROOT}")  # shown
    seen["tree"] = await until(page, "(() => { const t = [...document.querySelectorAll('#files .tree-line .name')]"
                                     ".map((e) => e.innerText); return t.includes('side-notes.md') && t; })()")
    seen["picked head"] = await until(page, f"(() => {{ const h = {HEAD}; return h.includes('other worktree') && h; }})()")  # the
                                                                             # folder's words say it; the branch names
                                                                             # the worktree
    seen["picked summary"] = await until(page, "(() => { const s = document.querySelector('#diff-tab .diff-summary')"
                                               ".innerText; return s.includes('fix/side') && s; })()")
    seen["picking"] = await sent(page)                                       # one pick
    seen["closed"] = (await page.eval(LIST))["open"]                         # the list went
    await person.shot("wt-02-another-shown")
    await click(person, "#files .branch > span")                             # the branch's name's own click
    seen["branch hidden"] = await until(page, "!window.__ade.state().view.branch_shown && "
                                              "document.querySelector('#files .branch span:not(.icon)').hidden")
    await click(person, "#files .branch-icon"); await click(person, "#files .wt-name")  # and back: the list's
                                                                             # last row
    seen["branch back"] = await until(page, "window.__ade.state().view.branch_shown")
    seen["branch clicks"] = await sent(page)                                 # two toggles, no list
    return seen                                                              # for the assertions


async def key_checks(person) -> dict:
    """Inside the open list: a mapped letter and ↵ run no command of the key map; ↓ ↓ ↵ picks the third row; Esc
    closes with the focus back where it was; a press outside closes and does nothing else."""
    seen, page = {}, person.page                                             # what was found; the page
    await opened(person)                                                     # row 00000002, its own worktree
    before = await page.eval("document.activeElement && document.activeElement.className")  # where the focus is
    await click(person, "#files .branch-icon")                               # opened
    await until(page, f"{LIST}.focus")                                       # the focus in the list
    await person.key("s")                                                    # mapped to `stop` in the key map
    await person.key("j")                                                    # and to a move of the selection
    await asyncio.sleep(0.8)                                                 # anything sent would be by now
    seen["letters"] = (await sent(page), (await page.eval(LIST))["open"])    # nothing (the opening's read only)
    await person.key("Escape")                                               # closed
    seen["esc"] = await until(page, f"(() => {{ const l = {LIST}; return !l.open && "
                                    "(document.activeElement && document.activeElement.className); })()")
    seen["focus before"] = before                                            # to compare
    await click(person, "#files .branch-icon")                               # again
    await until(page, f"{LIST}.focus")                                       # open
    await person.key("ArrowDown")                                            # the second row
    await person.key("ArrowDown")                                            # the third: the agent's
    seen["cursor"] = (await page.eval(LIST))["on"]                           # where the choice stands
    await person.key("Enter")                                                # picked, and nothing else
    seen["root"] = await until(page, f"{ROOT} === {json.dumps(AGENT)} && {ROOT}")  # shown
    seen["detached head"] = await until(page, f"(() => {{ const h = {HEAD}; return h.includes('3333333') && h; }})()")
    await asyncio.sleep(0.8)                                                 # anything else sent would be by now
    seen["enter"] = await sent(page)                                         # the opening's read, one pick
    await click(person, "#files .branch-icon")                               # open once more
    await until(page, f"{LIST}.open")                                        # open
    selected = await page.eval("window.__ade.state().view.selected")         # the selection
    await click_row(person, "00000001")                                      # a press outside, on another row
    seen["outside"] = (await page.eval(LIST))["open"], await page.eval("window.__ade.state().view.selected") == selected
    await asyncio.sleep(0.8)                                                 # anything sent would be by now
    seen["outside sent"] = await sent(page)                                  # the opening's read only
    await person.shot("wt-03-agent-shown")
    return seen                                                              # for the assertions


async def plain_checks(person) -> dict:
    """One worktree, or no repository: no mark, and a click on the folder opens nothing and sends nothing."""
    seen, page = {}, person.page                                             # what was found; the page
    await opened(person, listed=False)                                       # row 00000002, its head drawn
    seen["mark"] = await page.eval(MARK)                                     # none
    await click(person, "#files .root")                                      # a click on the folder
    await asyncio.sleep(0.8)                                                 # anything would show by now
    seen["list"], seen["sent"] = (await page.eval(LIST))["open"], await sent(page)
    return seen                                                              # for the assertions


async def run_with(tmp_path, scene, checks, evidence) -> dict:
    """Start the fake app with `scene`, run `checks` in headless Chrome, stop both."""
    app, url = await scene_app(*scene)                                       # the scene
    person = AutoPerson(url, evidence, tmp_path / "chrome-profile")          # headless, its own profile
    try:
        await person.start()                                                 # Chrome, then the page on the code
        assert await person.wait_ready()                                     # the first state drawn
        return await checks(person)                                          # what was seen
    finally:
        await person.stop()                                                  # Chrome ends
        app.send_signal(signal.SIGTERM)                                      # the fake app ends
        assert await asyncio.wait_for(app.wait(), 10) == 0                   # cleanly


def evidence_of(tmp_path, request) -> Path:
    """A person's folder for the screenshots, or the test's."""
    shots = request.config.getoption("--shots")                              # given on the command line
    return Path(shots).resolve() if shots else tmp_path / "evidence"         # where the screenshots land


def test_the_folder_opens_the_list_and_a_click_picks(tmp_path, request):
    # Catches: a head with no control while there are three worktrees, a list without the own first or without the
    # shown one marked, an opening that reads nothing (or reads twice), a pick that sends more than one command, a
    # tree, head or Diff tab that stays on the own worktree, or a branch whose click now opens the list.
    seen = asyncio.run(run_with(tmp_path, ("worktrees",), pointer_checks, evidence_of(tmp_path, request)))
    assert seen["mark"] is True and seen["head"].startswith("FILES ~/project-1 ") and "main" in seen["head"]
    assert seen["list"]["rows"] == [["~/project-1", "main", "this session's"], ["~/project-1-side", "fix/side"],
                                    ["~/project-1/.claude/worktrees/agent-1", "3333333"]]  # the own first, marked
    assert seen["list"]["cut"] == [True, True, True]                         # whole, or cut in its middle with «…»
    assert seen["list"]["on"] == [True, False, False] and seen["list"]["focus"] is True  # the shown one chosen
    assert seen["opening"] == ["worktrees"]                                  # one read when it opens
    assert seen["root"] == SIDE and "side-notes.md" in seen["tree"] and "util.py" not in seen["tree"]
    assert "other worktree" in seen["picked head"] and "fix/side" in seen["picked head"]  # said in words
    assert seen["summary"] != seen["picked summary"]                         # the Diff tab follows
    assert seen["picking"] == ["worktree"] and seen["closed"] is False       # one command; the list closed
    assert seen["branch hidden"] and seen["branch back"] and seen["branch clicks"] == ["toggle-branch", "worktrees",
                                                                                     "toggle-branch"]


def test_the_keys_inside_the_open_list(tmp_path, request):
    # Catches: a mapped letter or ↵ reaching the key map while the list is open (`s` stops a session, ↵ opens one:
    # the key map), Esc taken by the session or leaving the focus in the list, ↑ ↓ ↵ that do not pick, or a press
    # outside that closes the list and selects a row as well.
    seen = asyncio.run(run_with(tmp_path, ("worktrees",), key_checks, evidence_of(tmp_path, request)))
    assert seen["letters"] == (["worktrees"], True)                         # the opening's read; still open
    assert seen["esc"] == seen["focus before"] and seen["esc"]               # closed; the focus back where it was
    assert seen["cursor"] == [False, False, True]                            # ↓ ↓ on the third row
    assert seen["root"] == AGENT and "3333333" in seen["detached head"]      # its short commit where the branch stands
    assert seen["enter"] == ["worktrees", "worktree"]                        # ↵ picked, and nothing else ran
    assert seen["outside"] == (False, True) and seen["outside sent"] == ["worktrees"]  # consumed whole


def test_one_worktree_and_no_repository_have_no_control(tmp_path, request):
    # Catches: a mark or a list where there is nothing to switch between (one worktree; a folder outside git).
    evidence = evidence_of(tmp_path, request)                                # one folder for both
    one = asyncio.run(run_with(tmp_path / "one", ("files",), plain_checks, evidence))  # the scene `files`
    none = asyncio.run(run_with(tmp_path / "none", (), plain_checks, evidence))  # no repository
    assert one == none == {"mark": False, "list": False, "sent": []}         # the head as before the switch
