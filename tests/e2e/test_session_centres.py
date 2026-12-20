"""Each session keeps its own centre, in headless Chrome on the fake app (the scenes `files` and `shell`) at 1440×900:
a changed file and the Diff tab left on one row, a pick of another, a pick of the first: its Diff tab and its file
are back, drawn; a drawer shell typed into, another row shows no drawer, the first shows the drawer with that line;
the same for the Shell tab. Then a start «the session alone» over a layout left on a row's Diff tab with a file
(`centres_left`): the start card with no wing, and «Resume where I left» brings back the bar, the menu, the tab and
the file. The shells' stand-in is the fake composition's `cat -v`; no session and no shell of the person is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_session_centres.py [--shots DIR]
"""
import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command                                      # a page's command
from tests.e2e.shell_page import DRAWN, RUNNING, has, toggled                # the drawer's helpers
from tests.e2e.shell_tab_page import SHELL_TAB, TAB_RUNNING, TAB_SCREEN, click  # the Shell tab's helpers
from tests.e2e.shell_tab_page import has as tab_has                          # the Shell tab's screen holds a text
from tests.e2e.test_window import click_row, until                           # a row's click; a page condition
from tests.fakes.scenes.centres_left import FILE, ROW                        # the layout the start reads

pytestmark = pytest.mark.browser                                             # collected only with --e2e
ONE, TWO = ROW, "00000003"                                                   # two running rows of the default fixture
VIEW = "window.__ade.state().view"                                           # the shared view as pushed
PANEL = "window.__ade.state().panels.file"                                   # the file pane's facts as pushed
DRAWN_FILE = (f"(v => v.file === {FILE!r} && (e => !!e && e.offsetWidth > 0 && "
              "e.querySelector('.file-body').childElementCount > 0)(document.getElementById('filepane')) && "
              f"(p => p && p.path === v.file && p.mode)({PANEL}))({VIEW})")  # open, its lines drawn: its mode
NO_FILE = (f"(v => v.file === null && {PANEL} === null && "
           "(e => !e || e.offsetWidth === 0)(document.getElementById('filepane')))(" + VIEW + ")")  # none drawn


async def file_checks(person, _app) -> dict:
    """A's Diff tab and a changed file; B; A again."""
    page, seen = person.page, {}                                             # page 1; what was found
    await unfolded(person, ONE)                                              # the manager, A selected
    await command(page, "tab", {"tab": "diff"})                              # A's Diff tab
    await command(page, "open-file", {"path": FILE})                         # a changed file
    seen["left"] = await until(page, DRAWN_FILE, 20)                         # drawn, in its mode
    await person.shot("a_left")
    await click_row(person, TWO)                                             # B, never picked
    seen["b"] = await until(page, f"{VIEW}.selected === {TWO!r} && {VIEW}.tab === 'session' && {NO_FILE}", 15)
    await person.shot("b_picked")
    await click_row(person, ONE)                                             # A again
    seen["back"] = await until(page, f"{VIEW}.tab === 'diff' && {DRAWN_FILE}", 20)  # its tab and file, drawn
    await person.shot("a_back")
    return seen


async def drawer_checks(person, _app) -> dict:
    """A's drawer typed into; B; A again. Then A's Shell tab typed into; B; A again."""
    page, seen = person.page, {}                                             # page 1; what was found
    await unfolded(person, ONE)                                              # the manager, A selected
    await toggled(person, True)                                              # A's drawer, its shell
    await person.type("made up drawer line")                                 # typed there
    await until(page, has("made up drawer line"))                            # echoed
    await person.shot("a_drawer")
    await click_row(person, TWO)                                             # B, never picked
    seen["b_drawer"] = await until(page, f"{VIEW}.selected === {TWO!r} && !{VIEW}.shell && !({DRAWN}) && "
                                         f"!{RUNNING} && 'none'", 15)        # no drawer, no shell of its own
    await person.shot("b_no_drawer")
    await click_row(person, ONE)                                             # A again
    seen["a_drawer"] = await until(page, f"{DRAWN} && {RUNNING} && {has('made up drawer line')}", 15)  # alive
    await toggled(person, False)                                             # hidden by the person
    await click(person, SHELL_TAB)                                           # A's Shell tab: a page's click
    await until(page, f"{VIEW}.tab === 'shell' && {TAB_RUNNING}", 15)        # its shell
    await person.type("made up tab line")                                    # typed there
    await until(page, tab_has(TAB_SCREEN, "made up tab line"))               # echoed
    await click_row(person, TWO)                                             # B
    seen["b_tab"] = await until(page, f"{VIEW}.selected === {TWO!r} && {VIEW}.tab === 'session' && !{TAB_RUNNING}"
                                      " && 'session'", 15)                   # its own Session tab
    await click_row(person, ONE)                                             # A again
    seen["a_tab"] = await until(page, f"{VIEW}.tab === 'shell' && {TAB_RUNNING} && "
                                      f"{tab_has(TAB_SCREEN, 'made up tab line')}", 15)  # alive, its line
    return seen


async def start_checks(person, _app) -> dict:
    """The start «the session alone» over the layout left; «Resume where I left»."""
    page, seen = person.page, {}                                             # page 1; what was found
    await page.viewport(1440, 900)                                           # the drawn window's size
    seen["alone"] = await until(page, f"(v => v.selected === null && v.wings.length === 0 && v.last === {ONE!r} && "
                                      "v.widths.bar === 300 && !!document.querySelector('.start-act') && v)"
                                      f"({VIEW})", 15)                       # the card; the frame kept
    await person.shot("start_alone")
    box = await until(page, "(e => e && (r => [r.left + r.width / 2, r.top + r.height / 2])(e.getBoundingClientRect()))"
                            "([...document.querySelectorAll('.start-act')].find((e) => "
                            "e.innerText.includes('Resume where I left')))")  # the card's line
    await (await person.front()).mouse(box[0], box[1])                       # pressed
    seen["resumed"] = await until(page, f"{DRAWN_FILE} && (v => v.selected === {ONE!r} && v.wings.length === 2 && "
                                        f"v.tab === 'diff' && v.remembered === null && v)({VIEW})", 20)
    await person.shot("resumed")
    return seen


def test_a_pick_brings_back_the_tab_and_the_file(tmp_path, request):
    # Catches: the person's bug — A's file not open again after B, or B drawn on A's Diff tab with A's file.
    seen = run_pair(tmp_path, request, ("files", "shell"), file_checks)      # one run
    assert seen["left"] == "diff" and seen["back"] == "diff"                 # the changed file in its mode, twice
    assert seen["b"] is True                                                 # B: the Session tab, no file


def test_a_pick_brings_back_the_drawer_and_the_shell_tab_alive(tmp_path, request):
    # Catches: A's drawer or Shell tab shown empty over B, or lost when back on A, or its shell ended by a pick.
    seen = run_pair(tmp_path, request, ("files", "shell"), drawer_checks)    # one run
    assert seen["b_drawer"] == "none" and "made up drawer line" in seen["a_drawer"]  # none on B; A's, alive
    assert seen["b_tab"] == "session" and "made up tab line" in seen["a_tab"]  # the same for the Shell tab


def test_session_alone_then_resume_brings_back_the_frame_and_the_centre(tmp_path, request):
    # Catches: «Resume where I left» opening the session alone with no bar, or without its Diff tab and file.
    seen = run_pair(tmp_path, request, ("files", "shell", "centres_left"), start_checks)  # one run
    assert seen["alone"]["remembered"] == {"wings": ["bar", "menu"], "file": None, "centre": True}  # hidden by it
    assert seen["resumed"]["wings"] == ["bar", "menu"] and seen["resumed"]["file"] == FILE  # both back
