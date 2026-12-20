"""The scene `files`, in process with the real wiring and no server: with row 00000002 selected, the
pushed state holds its tree (marked by the real `Changes`), its seven pages and its two subagents; the scene's git
answers the lines the real `Changes` runs.
"""
import asyncio                                                               # the use cases are async

from ade import launcher                                                     # the composition
from ade.model.view import select                                            # the shared selection
from tests.fakes.app import FIXTURE_HOME, fake_adapters                      # the fake app's adapters
from tests.fakes.scenes import files                                         # under test
from tests.usecases.changes_rig import NUMSTAT, REV_PARSE, STATUS            # C's lines, written out


def test_the_scene_serves_the_tree_the_pages_and_the_strip(tmp_path):
    """Row 00000002 selected: the root listed and marked, seven pages, two subagents with their marks. Would
    catch: a scene that serves nothing the browser check can see."""
    adapters = fake_adapters(tmp_path, home=FIXTURE_HOME)                    # the fake app's defaults
    files.prepare(adapters, tmp_path)                                        # the scene
    backend = launcher.build(adapters)                                       # the real wiring

    async def body():
        await backend.sessions.poll_once()                                   # the fixture's rows
        backend.hub.apply(lambda view: select(view, "00000002"))             # selected
        await backend.sessions.poll_once()                                   # the follow rule
        return backend.hub.state()["panels"]
    panels = asyncio.run(body())
    root = panels["files"]["listings"][""]                                   # the checkout's top
    assert [(n["name"], n["mark"]) for n in root["nodes"]] == [
        ("billing", "modified"), ("docs", "modified"), ("tests", "modified"), ("leak", None), ("Makefile", None),
        ("pyproject.toml", None), ("README.md", None)]                       # hidden folders left out, marked
    assert panels["files"]["root"] == files.CHECKOUT and panels["files"]["notes"] == []
    assert [a["title"] for a in panels["artifacts"]] == [f"made-up page {i}" for i in range(1, 8)]
    assert [(s["agent"], s["mark"]) for s in panels["strip"]] == [("a0000000000000002", "◐"), ("a0000000000000001", "✓")]
    # (the running one first; the fake reader's subagent with no time is one just written)


def test_the_scenes_git_answers_the_lines_c_runs():
    """The scene's git answers C's own lines: `rev-parse` the checkout, its git directory and the folder's place;
    `status` the porcelain v2 records two commits ahead; `--numstat` the counts. Would catch: a scene that C's
    `Changes` reads as «not a git repository» or as a git that failed."""
    git = files.SceneGit()                                                   # the scene's

    async def body():
        return [await git.run(files.CHECKOUT, *line) for line in (STATUS, REV_PARSE, NUMSTAT)]
    status, top, numstat = asyncio.run(body())
    assert status.code == 0 and status.stdout.split(b"\0")[3] == b"# branch.ab +2 -0"
    assert top.stdout == b"/home/user/project-1\n/home/user/project-1/.git\n\n"  # root, git directory, no prefix
    assert numstat.stdout.split(b"\0")[:2] == [b"1\t1\tbilling/config/__init__.py", b"0\t41\tbilling/config/legacy.py"]
