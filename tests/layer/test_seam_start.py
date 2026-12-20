"""The seam's optional package at start (gate 9): `launcher.start` gives the seam the package's
name; absent, it is no layer and nothing is a failure; present, its `install(backend)` is called once and returns
None (off) or one object (installed); anything raised by the import or by `install` leaves the app without a layer.
Exactly one `start.layer` event per start says which, with the exception's type name and never its text or a path.
Every package is planted under a made-up name (`tests/layer/planted.py`); every expected value is written out here.
"""
import asyncio                                                               # the use cases are async

import pytest                                                                # parametrised cases

from tests.layer.planted import WELL, WELL_FILES, layers, plant, said, started  # made-up packages; the wiring
from tests.usecases.rig import entry                                         # list entries in the recorded shape

ROWS = [entry("0000000a"), entry("0000000b")]                                # two made-up sessions
SECRET = "made-up-secret /home/user/hidden.txt"                              # an exception's text: never logged


def test_no_package_says_none_once_and_nothing_of_a_layer_exists(tmp_path, monkeypatch):
    # Catches: a missing package taken for a failure, a second event, or a row, an extension or a file of a layer
    # where none is installed.
    for name in ("made_up_absent_layer", None):                              # not importable; no name asked at all
        backend = asyncio.run(started(tmp_path / str(name), monkeypatch, name, ROWS))  # started
        assert said(backend, "start.layer") == [{"state": "none"}], name     # once, `none`
        assert layers(backend) == {"0000000a": None, "0000000b": None}       # no row carries a layer's answer
        assert backend.hub.state()["extensions"] == []                       # the page loads nothing


def test_a_well_behaved_package_is_installed_and_its_refused_addresses_counted(tmp_path, monkeypatch):
    # Catches: a layer that is never asked, an address of another form put into the state, or the refusal not counted.
    plant(tmp_path, monkeypatch, "made_up_well_layer", WELL + "ANSWERS['00000000-0000-4000-8000-00000000000a'] = "
          "{'search': 'made-up-word'}\n", WELL_FILES)                       # an answer for the first row
    backend = asyncio.run(started(tmp_path, monkeypatch, "made_up_well_layer", ROWS))
    assert said(backend, "start.layer") == [{"state": "installed", "count": 1}]  # one address refused
    assert backend.hub.state()["extensions"] == [{"name": "mark", "module": "../layer/mark.js"}]  # the other kept
    assert layers(backend) == {"0000000a": {"search": "made-up-word"}, "0000000b": None}  # as given


def test_install_returning_none_is_off(tmp_path, monkeypatch):
    # Catches: a layer that chose to stay off still wired, or its choice logged as a failure.
    plant(tmp_path, monkeypatch, "made_up_off_layer", "def install(backend):\n    return None\n")
    backend = asyncio.run(started(tmp_path, monkeypatch, "made_up_off_layer", ROWS))
    assert said(backend, "start.layer") == [{"state": "off"}]                # once, `off`
    assert layers(backend) == {"0000000a": None, "0000000b": None} and backend.hub.state()["extensions"] == []


@pytest.mark.parametrize("source, error", [
    (f"def install(backend):\n    raise ValueError({SECRET!r})\n", "ValueError"),  # `install` raises
    ("import made_up_missing_inner_module\n", "ModuleNotFoundError"),         # imports a module that is missing
    (f"raise RuntimeError({SECRET!r})\n", "RuntimeError"),                    # raises at import, no ImportError
    ("def install(backend)\n    return None\n", "SyntaxError"),               # cannot even be compiled
    ("def install(backend):\n    return object()\n", "TypeError"),            # an object with no `state`
])
def test_anything_raised_by_the_import_or_by_install_is_failed_and_the_app_starts(tmp_path, monkeypatch, source, error):
    # Catches: a broken package that ends the start, a missing module inside it taken for «absent», the exception's
    # text or a path written to the log, or a row carrying a layer's answer after a failure.
    plant(tmp_path, monkeypatch, "made_up_broken_layer", source)             # a package that cannot install
    backend = asyncio.run(started(tmp_path, monkeypatch, "made_up_broken_layer", ROWS))
    assert said(backend, "start.layer") == [{"state": "failed", "error": error}]  # once, by the type's name
    assert layers(backend) == {"0000000a": None, "0000000b": None}           # the app started, the rows listed
    assert backend.hub.state()["extensions"] == []                           # nothing of the layer
    logged = repr(backend.adapters.log.events)                               # every event, as text
    assert "made-up-secret" not in logged and "/home/user/hidden" not in logged and "planted" not in logged
