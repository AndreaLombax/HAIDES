"""The fake app's scenes (`python -m tests.fakes.app --scene <name>`, `tests/fakes/scenes/`): the one plug point
through which a check serves something of its own without editing `tests/fakes/app.py`. In process, with the
server stood in for: nothing is served, the adapters each step was given are recorded."""
import json                                                                  # the fixtures
import sys                                                                   # made-up scene modules
import types                                                                 # a made-up scene module
from pathlib import Path                                                     # the fixtures; the app's folder

from ade import launcher                                                     # the composition the app calls
from tests.fakes import app                                                  # under test

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"                  # recorded, not produced by the code
LOOK = json.loads((FIXTURES / "look-sessions.json").read_text(encoding="utf-8"))["data"]  # the eight look rows
DEFAULT = json.loads((FIXTURES / "agents-list-run-p.json").read_text(encoding="utf-8"))["data"]  # the three


def stood_in(monkeypatch) -> list:
    """`launcher.build` recorded and `launcher.run` replaced: the steps in order, nothing served."""
    steps, real_build = [], launcher.build                                   # the record; the real wiring
    def build(adapters):
        """Recorded, then built for real."""
        steps.append(("build", adapters))                                    # the adapters it was given
        return real_build(adapters)                                          # as the app would serve it
    monkeypatch.setattr(launcher, "build", build)                            # what `main` calls
    monkeypatch.setattr(launcher, "run", lambda backend: steps.append(("run", backend)) or 0)  # never served
    return steps                                                             # read by the test


def scene(monkeypatch, name: str, steps: list, prepare: bool = True) -> None:
    """A made-up module `tests.fakes.scenes.<name>` whose `prepare` records (name, adapters, root, whether the root
    exists and the app's defaults are already made); `prepare=False` leaves the function out."""
    module = types.ModuleType(f"tests.fakes.scenes.{name}")                  # importable by that name
    if prepare:                                                              # the plug point's one function
        module.prepare = lambda adapters, root: steps.append(
            (name, adapters, root, root.is_dir() and "stop" in adapters.cli.outcomes))  # made before the scene
    monkeypatch.setitem(sys.modules, module.__name__, module)                # found before any file


def test_a_scene_prepares_the_adapters_and_the_root_before_the_backend_is_built(monkeypatch):
    """`prepare(adapters, root)` runs after the default fakes are made (the clock and the pty already the app's)
    and before `launcher.build`, which gets the very adapters the scene changed."""
    steps = stood_in(monkeypatch)                                            # nothing served
    scene(monkeypatch, "probe_a", steps)                                     # a made-up scene
    assert app.main(["--scene", "probe_a"]) == 0                             # served (stood in), cleanly
    (name, adapters, root, existed), (built, given), (ran, _backend) = steps  # three steps, in this order
    assert (name, built, ran) == ("probe_a", "build", "run") and given is adapters  # prepared, then built on it
    assert isinstance(adapters, launcher.Adapters) and existed and root.name.startswith("ade-fake-app-")  # defaults first
    assert adapters.env.home() == app.FIXTURE_HOME and not root.exists()    # the fixtures' home; the root removed


def test_two_scenes_run_in_the_order_given(monkeypatch):
    """`--scene` given twice: both prepared, in that order, on the same adapters and root."""
    steps = stood_in(monkeypatch)                                            # nothing served
    scene(monkeypatch, "probe_b", steps)                                     # made-up scenes
    scene(monkeypatch, "probe_a", steps)
    assert app.main(["--scene", "probe_b", "--scene", "probe_a"]) == 0       # b, then a
    assert [s[0] for s in steps] == ["probe_b", "probe_a", "build", "run"]   # in the order given, then served
    assert steps[0][1] is steps[1][1] is steps[2][1] and steps[0][2] == steps[1][2]  # one set of adapters, one root


def test_an_unknown_or_malformed_scene_ends_the_app_with_2_and_serves_nothing(monkeypatch, capsys):
    """A name with no module, a module without `prepare`, a name that is not letters, digits and `_`, or
    `--scene` with no name: exit code 2, a message on standard error, nothing built or served."""
    steps = stood_in(monkeypatch)                                            # nothing served
    scene(monkeypatch, "no_prepare", steps, prepare=False)                   # a module with no `prepare`
    for args in (["--scene", "no_such_scene"], ["--scene", "no_prepare"], ["--scene", "look.x"],
                 ["--scene", "../look"], ["--scene", ""], ["--scene"], ["--look", "--scene", "nope"]):
        assert app.main(args) == 2, args                                     # refused
        out, err = capsys.readouterr()                                       # what was printed
        assert out == "" and "scene" in err, (args, err)                     # said on standard error only
    assert steps == []                                                       # never built, never served


def test_look_and_no_option_serve_what_they_served(monkeypatch):
    """With no option the default fixture's three rows; `--look` the eight look rows, through the scene `look`,
    the same as `--scene look`; an argument the app does not know is still ignored."""
    steps = stood_in(monkeypatch)                                            # nothing served
    for args, rows in (([], DEFAULT), (["--look"], LOOK), (["--scene", "look"], LOOK), (["--whatever"], DEFAULT)):
        steps.clear()                                                        # one run each
        assert app.main(args) == 0, args                                     # served (stood in)
        assert steps[0][1].cli.entries == rows, args                         # what the list will say
