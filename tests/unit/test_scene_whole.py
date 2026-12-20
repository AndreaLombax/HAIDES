"""The scene `whole`, in process with the real wiring and no server: the look's third
row, selected, carries everything the window's states show at once (its Diff tab, its tree and branch two commits
ahead, seven pages, two subagents, the layer's trail and marks), and the settings scene's families are listed.
"""
import asyncio                                                               # the use cases are async

from ade import launcher                                                     # the composition
from ade.model.view import select                                            # the shared selection
from tests.fakes.app import FIXTURE_HOME, fake_adapters                      # the fake app's adapters
from tests.fakes.scenes import whole                                         # under test


def test_one_row_shows_every_panel(tmp_path):
    # Catches: a composition where one scene undoes another (an empty tree, no pages, no layer on the selected row).
    adapters = fake_adapters(tmp_path, home=FIXTURE_HOME)                    # the fake app's defaults
    whole.prepare(adapters, tmp_path)                                        # the scenes, composed
    backend = launcher.build(adapters)                                       # the real wiring

    async def body():
        await launcher.start(backend)                                        # settings, layer, the first read
        backend.hub.apply(lambda view: select(view, "0000000d"))             # the guide's row, the look's third
        await backend.sessions.poll_once()                                   # the follow rule
        await backend.sessions.poll_once()                                   # its counts, a poll later
        state = backend.hub.state()                                          # as pushed
        await launcher.stop(backend)                                         # the poll ends
        return state
    state = asyncio.run(body())
    panels, row = state["panels"], next(r for r in state["rows"] if r["key"] == "0000000d")  # the selected row
    assert row["counts"] == {"added": 80, "removed": 48} and panels["diff"]["counts"] == {"added": 80, "removed": 48}
    assert (panels["files"]["branch"], panels["files"]["ahead"]) == ("refactor/made-up-api", 2)
    assert [n["name"] for n in panels["files"]["listings"][""]["nodes"]] == ["assets", "docs", "guide", "tests", "README.md"]
    assert len(panels["artifacts"]) == 7 and [s["mark"] for s in panels["strip"]] == ["◐", "✓"]  # running first
    assert row["layer"] is None and state["extensions"] == []                # no layer: a layer's scene adds its facts
    assert adapters.fonts.families[0] == "Hack Nerd Font Mono"               # the settings scene's families
