"""The builder's configuration that links the window to its desktop entry: the dock groups the running window under
the installed entry only when the entry's file name and `StartupWMClass` match the window's class, which Electron takes
from `desktopName`. Read from `packaging/build.py` loaded by its path; nothing is built and `podman` is never started
(the steps are replaced by recorders). Expected values are written out here.
"""
import importlib.util                                                        # build.py, by its path
import json                                                                  # the written configuration
import sys                                                                   # the loaded module, registered
import tomllib                                                               # pyproject.toml, read by the check itself
from pathlib import Path                                                     # files

REPO = Path(__file__).resolve().parents[2]                                   # the repository's root
SPEC = importlib.util.spec_from_file_location("packaging_build_config", REPO / "packaging" / "build.py")
build = importlib.util.module_from_spec(SPEC)                                # loaded once
sys.modules[SPEC.name] = build                                               # its dataclass reads its own module
SPEC.loader.exec_module(build)                                               # its functions defined


def test_the_configuration_names_the_desktop_entry_its_window_class_and_its_category(monkeypatch, tmp_path):
    # Catches: a window the dock shows apart from its entry (no desktopName, no StartupWMClass), a desktop entry whose
    # file name differs from the window's class, or the app filed under the builder's default «Utility».
    monkeypatch.setattr(build, "podman_run", lambda *a, **k: 0)              # no container
    monkeypatch.setattr(build, "build_image", lambda *a, **k: 0)             # no image
    monkeypatch.setattr(build, "OUT", tmp_path)                              # the configuration written here
    assert build.main(["packages"]) == 0                                     # built (recorded)
    config = json.loads((tmp_path / "work" / "builder-config.json").read_text(encoding="utf-8"))  # as written
    assert config["extraMetadata"]["desktopName"] == "haides.desktop"        # Electron's app_id and WM_CLASS
    linux = config["linux"]                                                  # the Linux part
    assert (linux["syncDesktopName"], linux["category"]) == (True, "Development")  # the entry named by desktopName
    assert linux["desktop"] == {"entry": {"StartupWMClass": "haides"}}       # the entry's window class


def test_a_release_refuses_what_it_may_not_ship_by_name(monkeypatch, tmp_path, capsys):
    # Catches: a release built with the placeholder app id or with the angle-bracket placeholder in NOTICE, because the
    # switch read only product.json's empty and `.invalid` values; or a refusal that names neither.
    product = build.product_module()                                         # loaded from the real tree, once
    (tmp_path / "product.json").write_text(json.dumps({                      # every value filled but the id
        "name": "Orchard", "slug": "orchard", "appId": "dev.placeholder.orchard", "homepage": "https://orchard.example.org",
        "maintainer": "Orchard team <team@orchard.example.org>", "repository": "",
        "copyright": ""}), encoding="utf-8")                                 # no repository: refused by every build
    (tmp_path / "NOTICE").write_text("Orchard\nCopyright 2026 <creator>\n", encoding="utf-8")  # the placeholder line
    (tmp_path / "README.md").write_text("# Orchard\n", encoding="utf-8")     # nothing to name
    monkeypatch.setattr(build, "REPO", tmp_path)                             # the made-up tree
    try:
        build.say_product(True)                                              # a release
    except product.ProductError as error:                                    # refused
        said = str(error)                                                    # its words
    else:                                                                    # built from it
        said = ""                                                            # nothing refused
    assert "appId" in said and "dev.placeholder.orchard" in said and "<creator>" in said, said  # both named
    assert "repository" in said and "copyright" in said, said                # the placeholders named beside them


def test_the_configuration_names_the_licence_pyproject_states(monkeypatch, tmp_path):
    # Catches: packages whose metadata says `unknown` (the rpm's License tag, the deb's field) because the builder was
    # never told the licence, or told another one than pyproject.toml's.
    monkeypatch.setattr(build, "podman_run", lambda *a, **k: 0)              # no container
    monkeypatch.setattr(build, "build_image", lambda *a, **k: 0)             # no image
    monkeypatch.setattr(build, "OUT", tmp_path)                              # the configuration written here
    assert build.main(["packages"]) == 0                                     # built (recorded)
    config = json.loads((tmp_path / "work" / "builder-config.json").read_text(encoding="utf-8"))  # as written
    stated = tomllib.loads((REPO / "pyproject.toml").read_text(encoding="utf-8"))["project"]["license"]  # the one place
    assert config["extraMetadata"]["license"] == stated == "AGPL-3.0-only"   # given to the builder, written out
