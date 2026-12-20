"""What the Diff tab's use case promises the page: the Diff panel
carries a stamp that moves whenever a listed file's content may have changed; a diff's lines carry their
syntax pieces; a cut file says how many lines were left out; a file left open is pushed to its pane at
start. Over the real `Changes`, its rig's scripted git.
"""
import asyncio                                                               # the use cases are async

from ade import launcher                                                     # the start, as it runs
from ade.adapters.highlighter import Highlighter                             # the real classes
from ade.model.settings import DIFF_MAX_LINES                                # the cap per file's diff
from ade.model.tree import MODIFIED, FsEvent                                 # one change on disk
from ade.usecases.changes import Changes                                     # under test, with a highlighter
from tests.fakes.app import fake_adapters                                    # the backend over the fakes
from tests.usecases.changes_rig import DIFF, ROOT, STATUS, DiffRig, ordinary, status, untracked  # C's rig


def test_a_batch_moves_the_panels_stamp_though_the_counts_stay():
    # Catches (CC4, correctness): an edit that keeps a file's counts pushes the same panel, so the lines already
    # shown on the page stay stale.
    async def body():
        rig = DiffRig()
        rig.repository(ordinary(b"a.py"), numstat=b"1\t1\ta.py\0")           # one file, +1,-1
        row = rig.session()
        rig.select(row)
        await rig.changes.follow(row)                                        # the panel pushed
        for _ in range(20):                                                  # the watcher starts beside the read
            await asyncio.sleep(0)                                           # no time passes
        first = rig.diff_panel()["version"]                                  # its stamp
        rig.watch.push(FsEvent(MODIFIED, f"{ROOT}/a.py"))                    # a line edited: the counts stay +1,-1
        for _ in range(20):                                                  # the consumer's turns
            await asyncio.sleep(0)                                           # no time passes
        await rig.changes.follow(None)                                       # the watcher stops
        return first, rig.pushed
    first, pushed = asyncio.run(body())
    panels = [p["panels"]["diff"] for p in pushed if p["panels"]["diff"]]    # every Diff panel a page received
    assert panels[-1]["counts"] == panels[0]["counts"] and panels[-1]["version"] != first  # same counts, new stamp


def test_a_diffs_lines_carry_their_syntax_pieces():
    # Catches: a Diff tab drawn without its syntax colours, or a rule for them on the page.
    async def body():
        rig = DiffRig()
        changes = Changes(rig.git, rig.fs, rig.watch, rig.transcripts, rig.clock, rig.hub, rig.log, Highlighter())
        rig.repository(ordinary(b"a.py"))                                    # one changed file
        rig.git.answer(*STATUS, "--", ":(literal)a.py", stdout=status(ordinary(b"a.py")))
        rig.git.answer(*DIFF, ":(literal)a.py", stdout=b"diff --git a/a.py b/a.py\n@@ -1,1 +1,1 @@\n-x = 1\n+def go():\n")
        return await changes.file_diff(rig.session(), "a.py")
    lines = asyncio.run(body())["lines"]
    assert [line["pieces"] for line in lines] == [[["", "x = "], ["number", "1"]],  # a plain name stays plain
                                                  [["keyword", "def"], ["", " "], ["name", "go"], ["", "():"]]]


def test_a_cut_file_says_how_many_lines_were_left_out():
    # Catches: `… more lines` with no number, where the panel writes `… n more lines`.
    rig = DiffRig()
    rig.repository()                                                         # located
    rig.fs.add_file("big.txt", "".join(f"{n}\n" for n in range(DIFF_MAX_LINES + 5)))  # five over the cap
    rig.git.answer(*STATUS, "--", ":(literal)big.txt", stdout=status(untracked(b"big.txt")))  # untracked
    rig.fs.add_file("small.txt", "a\n")                                      # under the cap
    rig.git.answer(*STATUS, "--", ":(literal)small.txt", stdout=status(untracked(b"small.txt")))
    big = asyncio.run(rig.changes.file_diff(rig.session(), "big.txt"))
    small = asyncio.run(rig.changes.file_diff(rig.session(), "small.txt"))
    assert (big["cut"], big["more"]) == (True, 5) and (small["cut"], small["more"]) == (False, None)


def test_a_file_left_open_is_pushed_to_its_pane_at_start(tmp_path):
    # Catches: a file restored at start with an empty pane (nothing pushed `panels.file`).
    async def body():
        adapters = fake_adapters(tmp_path)                                   # the fixture's three sessions
        adapters.store.layout = {"selected": "00000001", "file": "src/a.py", "wings": ["bar"]}  # what was left
        adapters.fs.add_file("/home/user/project-1/src/a.py", "made-up\n")   # still on disk (a gone one closes)
        adapters.store.settings = {"start": "as_left"}                       # «Open on»: as left, the start under test
        backend = launcher.build(adapters)                                   # nothing read yet
        await launcher.start(backend)                                        # restored as left
        return backend.hub.state()
    state = asyncio.run(body())
    assert state["view"]["file"] == "src/a.py"                               # restored
    assert state["panels"]["file"] == {"path": "src/a.py", "mode": "text", "note": None, "file_kind": "code"}  # and pushed to its pane
