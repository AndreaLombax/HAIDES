"""The packages' inspection's new rules, read from `packaging/inspect_packages.py` loaded by its path:
the app's archive holds exactly the production packages of the app's lockfile (never `electron`, never `test/`), and
the updater's two files follow the rule (a normal build has neither; a feed build has the feed file everywhere and
`package-type` only in the deb and the rpm, each its own). Made-up archive headers; nothing is built. Expected values are
written out here.
"""
import importlib.util                                                        # inspect_packages.py, by its path
import json                                                                  # the shell's lockfile
import tomllib                                                               # pyproject.toml, read by the check itself
from pathlib import Path                                                     # files

import pytest                                                                # parametrised cases

REPO = Path(__file__).resolve().parents[2]                                   # the repository's root
SPEC = importlib.util.spec_from_file_location("packaging_inspect", REPO / "packaging" / "inspect_packages.py")
inspect = importlib.util.module_from_spec(SPEC)                              # loaded once
SPEC.loader.exec_module(inspect)                                             # its functions defined
SCRIPTS = ["main.js", "updates.js"]                                          # an app's modules, made up
DIR = {"files": {}}                                                          # an empty folder in a header


def header(top: dict) -> dict:
    """An asar header whose top holds `top`, beside `package.json` and the made-up modules."""
    return {"files": {"package.json": {"size": 1}, **{s: {"size": 1} for s in SCRIPTS}, **top}}


MODULES = {"node_modules": {"files": {"a": {"files": {"node_modules": {"files": {"c": DIR}}}}, "@s": {"files": {"b": DIR}}}}}


def test_the_shells_production_packages_are_the_dependency_and_its_own():
    # Catches: electron (a development dependency) or a tool counted among what ships, or a package of the updater left
    # out (these names go to the third-party notices).
    lock = json.loads((REPO / "shell" / "package-lock.json").read_text(encoding="utf-8"))  # the shell's
    assert inspect.lock_modules(lock) == [
        "node_modules/argparse", "node_modules/builder-util-runtime", "node_modules/debug",
        "node_modules/electron-updater", "node_modules/electron-updater/node_modules/semver", "node_modules/fs-extra",
        "node_modules/graceful-fs", "node_modules/js-yaml", "node_modules/jsonfile", "node_modules/lazy-val",
        "node_modules/lodash.escaperegexp", "node_modules/lodash.isequal", "node_modules/ms", "node_modules/sax",
        "node_modules/tiny-typed-emitter", "node_modules/universalify"]     # written out


def test_the_archives_packages_are_read_with_scopes_and_nested_ones():
    # Catches: a nested copy (electron-updater's own semver) or a scoped package missed by the reading.
    assert inspect.archive_modules(header(MODULES)) == ["node_modules/@s/b", "node_modules/a",
                                                        "node_modules/a/node_modules/c"]


def test_an_archive_with_exactly_the_packages_passes():
    # Catches: a rule that refuses the app as it should be packed.
    modules = ["node_modules/@s/b", "node_modules/a", "node_modules/a/node_modules/c"]  # the lockfile's
    assert inspect.archive_wrong(header(MODULES), SCRIPTS, modules) == []    # nothing differs
    assert inspect.archive_wrong(header({}), SCRIPTS, []) == []              # an app with no dependency


@pytest.mark.parametrize("top, modules, words", [
    ({"node_modules": {"files": {"electron": DIR}}}, ["node_modules/electron"], "node_modules/electron is packaged"),
    ({**MODULES, "test": DIR}, ["node_modules/@s/b", "node_modules/a", "node_modules/a/node_modules/c"], "test/"),
    (MODULES, ["node_modules/a"], "extra ['@s/b', 'c']"),
    ({}, ["node_modules/a"], "missing ['a']"),
    ({"node_modules": DIR}, [], "an app with no dependency"),
])
def test_an_archive_that_differs_is_refused_by_what_differs(top, modules, words):
    # Catches: electron shipped inside the app, the checks shipped, a package more or less than the lockfile's.
    found = inspect.archive_wrong(header(top), SCRIPTS, modules)             # the rule's answer
    assert any(words in line for line in found), found                       # named


def test_a_nested_package_hoisted_to_the_top_is_the_same_package():
    # Catches: a rule that refuses the build's own layout (electron-builder moved electron-updater's nested `semver` to
    # the archive's top, where no other `semver` is: Node finds it from electron-updater all the same).
    hoisted = {"node_modules": {"files": {"a": DIR, "c": DIR}}}             # `c` moved up from under `a`
    assert inspect.archive_wrong(header(hoisted), SCRIPTS, ["node_modules/a", "node_modules/a/node_modules/c"]) == []


def test_the_apps_modules_must_all_be_there():
    # Catches: a module of the shell left out of the archive (the app would fail at its first require).
    found = inspect.archive_wrong(header({}), [*SCRIPTS, "replace.js"], [])  # one module more in the app
    assert found == ["app.asar: modules ['main.js', 'updates.js'], the app's are ['main.js', 'replace.js', 'updates.js']"]


@pytest.mark.parametrize("kind", ["appimage", "deb", "rpm"])
def test_a_normal_build_has_no_feed_file_and_no_package_type(kind):
    # Catches: a normal build carrying a feed (the app would ask the outside) or a package type the updater reads.
    assert inspect.feed_wrong(kind, False, None, False, kind) == []          # as it should be
    assert inspect.feed_wrong(kind, True, None, False, kind) == [f"{kind}: resources/app-update.yml is there"]
    assert inspect.feed_wrong(kind, False, kind, False, kind) == [f"{kind}: resources/package-type is '{kind}', wanted None"]


def test_a_feed_build_has_the_feed_everywhere_and_its_own_package_type_in_the_deb_and_the_rpm_only():
    # Catches: the AppImage carrying the deb's or the rpm's type (the three targets share one folder), or a deb with
    # the rpm's (its updater would download the other package).
    assert [inspect.feed_wrong(k, True, t, True, k) for k, t in (("appimage", None), ("deb", "deb"), ("rpm", "rpm"))] == [[], [], []]
    assert inspect.feed_wrong("AppImage", True, "rpm", True, "appimage") == ["AppImage: resources/package-type is 'rpm', wanted None"]
    assert inspect.feed_wrong("deb", True, "rpm", True, "deb") == ["deb: resources/package-type is 'rpm', wanted 'deb'"]
    assert inspect.feed_wrong("rpm", False, "rpm", True, "rpm") == ["rpm: resources/app-update.yml is missing"]


# The licence files and the icons each package must carry: fed made-up listings, as above; nothing is built.
SLUG = json.loads((REPO / "product.json").read_text(encoding="utf-8"))["slug"]  # every derived name
ROOT = "opt/Made/"                                                           # a deb's or an rpm's install root
FILE = ("f", 0o644, "")                                                      # a plain file in a listing
THREE = ("LICENSE", "NOTICE", "THIRD_PARTY_NOTICES.md")                      # the repository's, in resources/
HICOLOR = [f"usr/share/icons/hicolor/{n}x{n}/apps/{SLUG}.png" for n in (16, 24, 32, 48, 64, 128, 256, 512)]


def listing(drop: str = "") -> dict:
    """A deb's entries with everything the rules ask for, but `drop`."""
    paths = [f"{ROOT}resources/product.json", *(f"{ROOT}resources/{n}" for n in THREE), f"{ROOT}LICENSE.electron.txt",
             f"{ROOT}LICENSES.chromium.html", *HICOLOR, f"usr/share/applications/{SLUG}.desktop"]  # the package
    return {p: FILE for p in paths if p != drop}                             # one left out, or none


def repository(path: str) -> bytes:
    """A member's bytes read as the repository's own file of the same name (what a good package carries)."""
    return (REPO / path.rsplit("/", 1)[-1]).read_bytes()                     # LICENSE, NOTICE, the notices


def test_a_package_with_its_licence_files_and_icons_passes():
    # Catches: a rule that refuses a package as it should be built.
    assert inspect.notices_wrong("deb", listing(), repository) == []         # the three, and Electron's two
    assert inspect.icons_wrong("deb", listing(), SLUG, f"[Desktop Entry]\nIcon={SLUG}\n") == []
    assert inspect.icons_wrong("AppImage", {".DirIcon": FILE}, SLUG, None) == []


@pytest.mark.parametrize("name", [*THREE, "LICENSE.electron.txt", "LICENSES.chromium.html"])
def test_a_licence_file_missing_is_refused_by_name(name):
    # Catches: a package shipped without the licence, the notice, the third-party notices or Electron's own two.
    drop = f"{ROOT}{name}" if name.startswith("LICENSE") and "." in name else f"{ROOT}resources/{name}"
    assert inspect.notices_wrong("deb", listing(drop), repository) == [f"deb: no {drop}"]


def test_a_licence_file_with_other_bytes_is_refused():
    # Catches: a package carrying an older notices file than the repository's.
    other = lambda path: b"made-up" if path.endswith("NOTICE") else repository(path)  # one file differs
    assert inspect.notices_wrong("rpm", listing(), other) == [f"rpm: {ROOT}resources/NOTICE is not the repository's"]


def test_a_missing_size_a_wrong_icon_name_or_no_diricon_is_refused_by_name():
    # Catches: a package whose desktop entry shows no icon, a blurred icon where a size is missing, an AppImage with
    # no icon of its own.
    assert inspect.icons_wrong("deb", listing(HICOLOR[3]), SLUG, f"Icon={SLUG}\n") == [f"deb: no {HICOLOR[3]}"]
    assert inspect.icons_wrong("rpm", listing(), SLUG, "Icon=made-up\n") == [
        "rpm: the desktop entry's Icon=made-up names no icon of the package"]
    assert inspect.icons_wrong("rpm", listing(), SLUG, None) == [f"rpm: no usr/share/applications/{SLUG}.desktop"]
    assert inspect.icons_wrong("AppImage", {}, SLUG, None) == ["AppImage: no .DirIcon"]


def test_each_production_package_in_the_archive_keeps_a_licence_file():
    # Catches: a package of the app shipped without its licence text (the notices point at it inside the archive).
    kept = {"files": {"LICENSE": {"size": 1}}}                               # a package folder with its licence
    top = {"node_modules": {"files": {"a": {"files": {"LICENSE.md": {"size": 1}}}, "c": kept, "@s": {"files": {
        "b": {"files": {"index.js": {"size": 1}}}}}}}}                       # `c` hoisted from under `a`; `b` none
    found = inspect.archive_licences_wrong(header(top), ["node_modules/a", "node_modules/a/node_modules/c",
                                                         "node_modules/@s/b"], "")
    assert found == ["app.asar: node_modules/@s/b keeps no licence file"]


def test_a_desktop_entry_names_its_window_class_and_the_development_category():
    # Catches: a deb or an rpm whose desktop entry the dock cannot match to the running window (no StartupWMClass, or
    # another class than the slug), or one filed outside «Development» in the menu.
    good = f"[Desktop Entry]\nName=HAIDES\nIcon={SLUG}\nStartupWMClass={SLUG}\nCategories=Development;\n"  # as built
    assert inspect.desktop_wrong("deb", SLUG, good) == []                    # both there
    assert inspect.desktop_wrong("deb", SLUG, good.replace(f"StartupWMClass={SLUG}\n", "")) == [
        f"deb: the desktop entry has no StartupWMClass={SLUG}"]              # the class missing
    assert inspect.desktop_wrong("rpm", SLUG, good.replace("Development;", "Utility;")) == [
        "rpm: the desktop entry's Categories= holds no Development"]         # the builder's default category
    assert inspect.desktop_wrong("deb", SLUG, None) == []                    # no entry: `icons_wrong` names it


def test_a_package_with_no_licence_file_passes_only_when_the_notices_print_its_text_under_its_name():
    # Catches: a package shipped with no licence text and nobody told, or one let through because its name stands in a
    # table row of the notices (a row says nothing of the text) or under another package's heading.
    top = {"node_modules": {"files": {"made-up": {"files": {"index.js": {"size": 1}}}}}}  # no licence file
    named = ["app.asar: node_modules/made-up keeps no licence file"]         # the refusal
    row = "| made-up | 1.0.0 | MIT | its package ships no licence file |\n"   # a table row alone
    section = "\n### made-up 1.0.0\n\nIts package ships no licence file.\n\n```text\nmade-up terms\n```\n"  # its text
    assert inspect.archive_licences_wrong(header(top), ["node_modules/made-up"], "") == named  # no notices
    assert inspect.archive_licences_wrong(header(top), ["node_modules/made-up"], row) == named  # a row is no text
    assert inspect.archive_licences_wrong(header(top), ["node_modules/made-up"], row + section) == []  # its text
    other = section.replace("### made-up 1.0.0", "### made-up-two 1.0.0")   # another package's heading
    assert inspect.archive_licences_wrong(header(top), ["node_modules/made-up"], row + other) == named
    bare = "\n### made-up 1.0.0\n\nIts package ships no licence file.\n"  # a heading with no text under it
    assert inspect.archive_licences_wrong(header(top), ["node_modules/made-up"], bare) == named


def test_the_deb_and_the_rpm_state_the_licence_pyproject_names():
    # Catches: a deb or an rpm built with `License: unknown` (the builder told no licence), or another than pyproject's.
    stated = tomllib.loads((REPO / "pyproject.toml").read_text(encoding="utf-8"))["project"]["license"]  # the one place
    for kind, name in (("deb", "Made_1.0.0_amd64.deb"), ("rpm", "Made-1.0.0.x86_64.rpm")):  # each package
        found = inspect.licence_wrong(kind, Path(name), "unknown")           # a made-up answer of the tool
        assert len(found) == 1 and found[0].startswith(f"{kind}: ") and "unknown" in found[0] and stated in found[0]
        assert inspect.licence_wrong(kind, Path(name), stated) == []         # the id: nothing


ENTRY = "[Desktop Entry]\nName=HAIDES\nExec={}\nIcon=haides\n"                 # an AppImage's own entry, made up


@pytest.mark.parametrize("run, wrong", [
    ("AppRun %U", []),                                                       # no option added: it starts
    ("AppRun --no-sandbox %U", ["AppImage: its desktop entry's Exec=AppRun --no-sandbox %U, not AppRun %U"]),
])
def test_the_appimage_s_own_entry_adds_no_option_to_its_command(run, wrong):
    # Catches: the builder's default `--no-sandbox` back in the AppImage's own entry, which a tool or an agent copies
    # into the menu, and the shell then refuses to start.
    assert inspect.appimage_entry_wrong(ENTRY.format(run), "haides") == wrong


def test_an_appimage_with_no_entry_of_its_own_is_named():
    # Catches: a missing entry read as a pass.
    assert inspect.appimage_entry_wrong(None, "haides") == ["AppImage: no haides.desktop"]


def test_the_build_asks_for_no_option_on_the_appimage_s_entry():
    # Catches: the setting removed, which gives the builder's default `--no-sandbox` (toolset 0.0.0).
    config = json.loads((REPO / "packaging" / "electron-builder.json").read_text(encoding="utf-8"))
    assert config["appImage"]["executableArgs"] == []                        # written out
