"""The fake app and the layer: it installs a layer only when told, `--layer <dotted package>`
(none by default: an importable real layer is never picked up by the fake app), and `--scene` also takes a dotted
module name from outside `tests/fakes/scenes/`. A `--layer` or a dotted `--scene` that cannot be imported, or a layer
with no `install`: exit code 2, said on standard error, nothing served. In process, the server stood in for.
"""
from ade import launcher                                                     # the name the seam is given at start
from tests.fakes import app                                                  # under test
from tests.unit.test_fake_scenes import DEFAULT, stood_in                    # the default rows; nothing served

MADE_UP = "tests.fakes.layer_madeup"                                         # the made-up layer of the public suite


def asked(monkeypatch, steps: list) -> None:
    """Record, at the stood-in `run`, the package name the seam would be given."""
    monkeypatch.setattr(launcher, "run", lambda backend: steps.append(("run", launcher.LAYER_PACKAGE)) or 0)


def test_no_layer_unless_told_and_the_one_named_when_told(monkeypatch):
    # Catches: the fake app picking up an importable real layer by itself, or not installing the one it was given,
    # or leaving the name changed for whoever runs after it in the same process.
    before = launcher.LAYER_PACKAGE                                          # the launcher's own name
    for args, name in (([], None), (["--layer", MADE_UP], MADE_UP)):         # untold; told
        steps = stood_in(monkeypatch)                                        # nothing served
        asked(monkeypatch, steps)                                            # the name at the run
        assert app.main(args) == 0, args                                     # served (stood in)
        assert steps[-1] == ("run", name), args                              # the seam's name during the run
        assert launcher.LAYER_PACKAGE == before                              # given back after it


def test_a_dotted_scene_is_imported_from_outside_the_scenes_folder(monkeypatch):
    # Catches: a scene of the made-up layer that cannot be run, or a plain name no longer read from the folder.
    steps = stood_in(monkeypatch)                                            # nothing served
    assert app.main(["--scene", f"{MADE_UP}.scene"]) == 0                    # its own module
    assert steps[0][1].cli.entries == DEFAULT                                # the default rows, as the scene keeps them


def test_a_layer_or_a_dotted_scene_that_cannot_be_imported_ends_with_2(monkeypatch, capsys):
    # Catches: a misspelt layer or scene served as if nothing had been asked, or a layer with no `install` served.
    steps = stood_in(monkeypatch)                                            # nothing served
    for args, word in ((["--layer", "made_up.no_such_layer"], "layer"), (["--layer", "json"], "install"),
                       (["--layer"], "layer"), (["--scene", "made_up.no_such_scene"], "scene"),
                       (["--layer", "../x"], "layer")):                       # none of them can be served
        assert app.main(args) == 2, args                                     # refused
        out, err = capsys.readouterr()                                       # what was printed
        assert out == "" and word in err, (args, err)                        # said on standard error only
    assert steps == []                                                       # never built, never served
