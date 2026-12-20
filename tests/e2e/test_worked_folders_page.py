"""The checkouts a session worked in, in the Files switch: headless Chrome on the fake app with the scene
`worked_folders` (row `00000002` started in `~/project-1`, no repository, read in a clone beside it and in one nested
in it; a scratch file, a folder gone, a refused write and a clone only built by a command are never offered). The
head shows `folders` in the branch's place, with its dot, and the list says which is the session's own and which
were worked in; nothing is shown in their place until one is pressed; a pressed one shows its tree, branch and words,
and the own comes back.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_worked_folders_page.py [--shots DIR]
"""
import asyncio                                                               # the browser and the app's process
import json                                                                  # values written into page scripts
import signal                                                                # the fake app's end
from pathlib import Path                                                     # the evidence

import pytest                                                                # the `browser` marker

from tests.e2e.person import AutoPerson                                      # headless Chrome on the page
from tests.e2e.test_window import until                                      # a page condition
from tests.e2e.test_worktree_switch import HEAD, LIST, ROOT, click, opened, scene_app  # the switch's own probes
from tests.fakes.scenes.worked_folders import CHECKOUT, CLONE                # the start folder; the clone

pytestmark = pytest.mark.browser                                             # collected only with --e2e
TREE = "[...document.querySelectorAll('#files .tree-line')].map((e) => e.innerText.replace(/\\s+/g, ' ').trim())"
OWN_LINES = ["vendor", "notes.md"]                                         # project-1's top
ROWS = [["~/project-1", "", "this session's"], ["~/clone-1", "", "worked in by this session"],
        ["~/project-1/vendor/lib-1", "", "worked in by this session"]]       # as the list draws them


async def run(tmp_path, request, checks) -> dict:
    """The scene's app and Chrome, row 00000002 opened, `checks(person)` run; what they saw."""
    shots = request.config.getoption("--shots")                              # a person's folder, or the test's
    evidence = Path(shots).resolve() if shots else tmp_path / "evidence"     # where the screenshots land
    app, url = await scene_app("worked_folders")                             # the scene
    person = AutoPerson(url, evidence, tmp_path / "chrome-profile")          # headless, its own profile
    try:
        await person.start()                                                 # Chrome, then the page on the code
        assert await person.wait_ready()                                     # the first state drawn
        await opened(person)                                                 # row 00000002, its Files drawn
        return await checks(person)                                          # what was seen
    finally:
        await person.stop()                                                  # Chrome ends
        app.send_signal(signal.SIGTERM)                                      # the fake app ends
        assert await asyncio.wait_for(app.wait(), 10) == 0                   # cleanly


async def list_checks(person) -> dict:
    """The head once the folders are pushed, the root then and a while later, the list opened by the control."""
    seen, page = {}, person.page                                             # what was found; the page
    seen["head"] = await until(page, f"(() => {{ const h = {HEAD}; return h && !!document.querySelector('#files .wt-folders:not([hidden]) .opener-dot:not([hidden])') && h; }})()")
    seen["root"] = await page.eval(ROOT)                                     # Files' folder as the list arrived
    await click(person, "#files .wt-folders")                                # the opener
    seen["list"] = await until(page, f"(() => {{ const l = {LIST}; return l.open && l.rows.length === 3 && l; }})()")
    await person.shot("worked-01-list-open")
    await asyncio.sleep(2.5)                                                 # two more polls
    seen["root later"] = await page.eval(ROOT)                               # still the session's own
    return seen                                                              # for the assertions


def test_the_switch_offers_the_checkouts_worked_in_and_shows_none_by_itself(tmp_path, request):
    # Catches: a session started in a plain folder that worked in a clone with no switch at all (the person's
    # report), a scratch file, a gone folder, a refused write or a clone only built by a command offered, the rows'
    # words missing, or Files moved to a folder worked in without a press.
    seen = asyncio.run(run(tmp_path, request, list_checks))
    assert seen["head"] == "FILES ~/project-1"                               # the folder, words only
    assert seen["list"]["rows"] == ROWS                                      # no secret-1, built-1, gone-1, /tmp
    assert seen["list"]["on"] == [True, False, False]                        # the choice on the folder shown
    assert seen["root"] == seen["root later"] == CHECKOUT                    # never moved by itself


async def pick_checks(person) -> dict:
    """The clone pressed in the list: its tree, its head; then the own pressed back."""
    seen, page = {}, person.page                                             # what was found; the page
    await until(page, f"(() => {{ const h = {HEAD}; return h && !!document.querySelector('#files .wt-folders:not([hidden]) .opener-dot:not([hidden])') && h; }})()")  # pushed
    await click(person, "#files .wt-folders")                                # the list
    await until(page, f"{LIST}.open")                                        # open
    await click(person, f"#files .wt-row[data-folder={json.dumps(CLONE)}]")  # the clone pressed
    seen["root"] = await until(page, f"{ROOT} === {json.dumps(CLONE)} && {ROOT}")  # shown
    seen["tree"] = await until(page, f"(() => {{ const t = {TREE}; return t.includes('README.md') && t; }})()")
    seen["head"] = await until(page, f"(() => {{ const h = {HEAD}; return h.includes('main') && h; }})()")  # its branch
    seen["folder"] = await page.eval("document.querySelector('#files .root').title")  # the folder, whole on hover
    await person.shot("worked-02-clone-shown")
    await click(person, "#files .branch-icon")                               # the list again
    await until(page, f"{LIST}.open")                                        # open
    await click(person, f"#files .wt-row[data-folder={json.dumps(CHECKOUT)}]")  # the own pressed
    seen["back"] = await until(page, f"{ROOT} === {json.dumps(CHECKOUT)} && {ROOT}")  # shown again
    seen["own tree"] = await until(page, f"(() => {{ const t = {TREE}; return t.includes('notes.md') && t; }})()")
    return seen                                                              # for the assertions


def test_a_pressed_folder_shows_its_tree_and_the_own_comes_back(tmp_path, request):
    # Catches: a folder worked in that cannot be shown, Files keeping the start folder's tree after the press, the
    # head not saying «other folder» or its branch, or no way back to the session's own folder.
    seen = asyncio.run(run(tmp_path, request, pick_checks))
    assert seen["root"] == CLONE                                             # the clone's tree
    assert seen["tree"] == ["src M", "README.md"]                          # its top, its change marked
    head = seen["head"]                                                      # its folder is cut in its middle
    assert head.startswith("FILES ~/") and head.endswith("1 other folder main"), head  # its words, branch
    assert seen["folder"] == CLONE                                           # the folder the head names
    assert seen["back"] == CHECKOUT and seen["own tree"] == OWN_LINES        # the own again
