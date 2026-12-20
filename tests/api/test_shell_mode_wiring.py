"""The shell's mode through the fakes: the launcher's one line hands the parent link the clean stop
and the window's opener; an outside caller's `open-window` becomes an `ADDRESS` line and starts nothing; the fake app
with the scene `parent` answers `address` and ends at the end of its input (the shell's checks run on it).
"""
import asyncio                                                               # the loop; the fake app's process
import io                                                                    # the parent's end, in memory

import pytest                                                                # the autouse folders

from ade import launcher                                                     # under test
from ade.adapters.parent_link import ParentLink                              # the real link
from ade.adapters.shell_window import ShellWindow                            # the real window of the mode
from ade.usecases.commands.table import Caller, Via                          # an outside caller
from tests.desktop_rig import ADDRESS, never_left, own_folders                # the rig of a backend in a process
from tests.fakes.app import fake_adapters                                    # a fake for every adapter
from tests.fakes.browser import FakeBrowser                                  # the recording opener
from tests.fakes.parent_link import FakeParentLink                           # the parent, a list
from tests.shell_rig import ended_by_eof, next_address, shell_env, stand_in_shell, started

OUTSIDE = Caller(Via.CONTROL, None, "a script")                              # `ade open-window` from a terminal


@pytest.fixture(autouse=True)
def own(tmp_path, monkeypatch):
    """HOME and the XDG folders under the test's own folder."""
    return own_folders(monkeypatch, tmp_path)                                # never the person's


class Playing(FakeParentLink):
    """A parent that asks for one more address after the first line, then closes its input after the second."""

    def say_address(self, url: str) -> None:
        """Kept; then the parent's next move, on the backend's loop."""
        super().say_address(url)                                             # kept
        move = self.ask if len(self.lines) == 1 else self.end                # `address`, then the end
        asyncio.get_running_loop().call_soon(move)                           # as a line read later would come


def test_the_launcher_hands_the_link_the_clean_stop_and_the_window(tmp_path):
    # Catches: a link never started (the input's end would never end the backend), an `address` that reaches
    # nothing, or a stop other than the clean one (`run`'s code 0 and the control file removed).
    adapters = fake_adapters(tmp_path / "app")                               # one fake per adapter
    built, opener = [], FakeBrowser()                                        # the backend, once made; the opener
    adapters.parent = parent = Playing()                                     # the shell, played
    adapters.browser = ShellWindow(parent, lambda: built[0].access.port, opener=opener.open_window)
    built.append(launcher.build(adapters))                                   # every use case
    assert launcher.run(built[0]) == 0                                       # served, then the input's end
    first, second = parent.lines                                             # the load, then the asked one
    port = built[0].access.port                                              # the one bound
    assert first.startswith(f"{ADDRESS}http://127.0.0.1:{port}/") and second.startswith(f"{ADDRESS}http://127.0.0.1:{port}/")
    assert first != second and opener.opened == []                           # two codes; no browser
    assert not adapters.env.app_dirs().runtime.joinpath("control.json").exists()  # the clean stop removed it


def test_an_outside_callers_open_window_prints_an_address_line_and_starts_nothing(tmp_path):
    # Catches: `ade open-window` (the control command) starting a browser beside the shell's window instead of asking
    # the shell to show its own.
    async def body():
        adapters = fake_adapters(tmp_path / "app")                           # one fake per adapter
        out, opener = io.StringIO(), FakeBrowser()                           # the parent's end; the opener
        built: list = []                                                     # the backend, once made
        adapters.parent = ParentLink(adapters.log, out=out)                  # the real link, into memory
        adapters.browser = ShellWindow(adapters.parent, lambda: built[0].access.port, opener=opener.open_window)
        built.append(launcher.build(adapters))                               # every use case
        built[0].access.port = 43210                                         # as after the bind
        answer = await built[0].table.call("open-window", {}, OUTSIDE)       # from a terminal, off the loop
        return answer, out.getvalue(), opener.opened
    answer, said, opened = asyncio.run(body())
    assert answer["ok"] is True and opened == []                             # done; nothing started
    assert said.startswith(f"{ADDRESS}http://127.0.0.1:43210/") and said.count("\n") == 1  # one line


def test_the_fake_app_with_the_scene_parent_answers_address_and_ends_at_the_end_of_its_input(own, tmp_path):
    # Catches: a fake app that ignores its input, so that the shell's checks could not run
    # against it: `address` unanswered, or a closed input that ends nothing.
    shell, _mark = stand_in_shell(tmp_path / "standin")                      # never needed by the fakes; set all
    env = shell_env(own, shell)                                              # the same as the real mode's checks

    async def body():
        app = await started(env, "-m", "tests.fakes.app", "--scene", "parent")  # the fake app as a shell's child
        try:
            first = await next_address(app.stdout)                           # the window's load
            app.stdin.write(b"address\n")                                    # the shell asks again
            await app.stdin.drain()                                          # sent
            second = await next_address(app.stdout)                          # a fresh one
            return first, second, *(await ended_by_eof(app))
        finally:
            await never_left(app)                                            # killed if it hangs
    first, second, code, rest, err = asyncio.run(body())
    assert first.startswith("http://127.0.0.1:") and second.startswith(first.rsplit("/", 1)[0] + "/")
    assert first != second and code == 0 and ADDRESS not in rest, err        # two codes; the clean end
