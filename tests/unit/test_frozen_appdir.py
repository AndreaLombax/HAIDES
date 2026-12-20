"""In the AppImage, electron-builder's `AppRun` puts the AppImage's
own folder first in `LD_LIBRARY_PATH`, `PATH` and `XDG_DATA_DIRS` and sets `GSETTINGS_SCHEMA_DIR` under it, for the
whole tree it starts: the window, the backend, and so every program the backend starts. At the packaged start,
`env.clean_library_path()` drops every entry equal to `$APPDIR` or under it from the three lists (a list left empty is
removed) and unsets `GSETTINGS_SCHEMA_DIR` when what it names lies under it; with no absolute `APPDIR`, or from
source, nothing changes. Made-up values; the packaged state put in `self_exec`; one value compared at a time.
"""
import os                                                                    # the process's own environment

from ade.adapters import env, self_exec                                      # the repair; whether packaged

APPDIR = "/run/orchard/.mount_ab12"                                          # made up: where an AppImage is mounted
BUNDLE = f"{APPDIR}/resources/backend/_internal"                             # the frozen folder inside it
NAMES = ("LD_LIBRARY_PATH", "LD_LIBRARY_PATH_ORIG", "PATH", "XDG_DATA_DIRS", "GSETTINGS_SCHEMA_DIR")  # the ones read


def seen(name: str) -> "str | None":
    """One variable of the process's environment (an assertion then shows that value alone)."""
    return os.environ.get(name)                                              # or None


def as_apprun_left_it(monkeypatch, appdir: str = APPDIR) -> None:
    """The environment a packaged backend finds in the AppImage: AppRun's entries first, the bootloader's on top."""
    monkeypatch.setattr(self_exec, "is_packaged", lambda: True)              # inside the packaged app
    monkeypatch.setenv("APPDIR", appdir)                                     # as the AppImage's runtime exports it
    monkeypatch.setenv("LD_LIBRARY_PATH", f"{BUNDLE}:{APPDIR}/usr/lib")      # the bootloader's, then AppRun's
    monkeypatch.setenv("LD_LIBRARY_PATH_ORIG", f"{APPDIR}/usr/lib")          # what the backend's parent had
    monkeypatch.setenv("PATH", f"{APPDIR}:{APPDIR}/usr/sbin:/usr/local/bin:/usr/bin")  # AppRun's two, then the person's
    monkeypatch.setenv("XDG_DATA_DIRS", f"{APPDIR}/usr/share/:/srv/own/share:/usr/share/")  # AppRun's, then others
    monkeypatch.setenv("GSETTINGS_SCHEMA_DIR", f"{APPDIR}/usr/share/glib-2.0/schemas")  # AppRun's alone


def test_the_appimages_folder_leaves_every_list(monkeypatch):
    # Catches a packaged backend whose children (claude, a pty's shell, git, the browser) start with the AppImage's
    # libraries and programs first.
    as_apprun_left_it(monkeypatch)                                           # as AppRun and the bootloader left it
    env.clean_library_path()                                                 # the packaged start's repair
    assert seen("LD_LIBRARY_PATH") is None                                   # AppRun's entry was its only one
    assert seen("LD_LIBRARY_PATH_ORIG") is None                              # the bootloader's note gone
    assert seen("PATH") == "/usr/local/bin:/usr/bin"                         # the person's, written out
    assert seen("XDG_DATA_DIRS") == "/srv/own/share:/usr/share/"             # the others, in their order
    assert seen("GSETTINGS_SCHEMA_DIR") is None                              # it named the AppImage's folder


def test_a_neighbour_with_the_same_prefix_stays(monkeypatch):
    # Catches a comparison by text prefix that would drop a folder merely named like the AppImage's.
    as_apprun_left_it(monkeypatch)                                           # as AppRun left it
    monkeypatch.setenv("PATH", f"{APPDIR}:{APPDIR}-tools/bin:/usr/bin")      # a sibling, not under it
    monkeypatch.setenv("GSETTINGS_SCHEMA_DIR", "/srv/own/schemas")           # the person's own
    env.clean_library_path()                                                 # the repair
    assert seen("PATH") == f"{APPDIR}-tools/bin:/usr/bin"                    # the sibling kept
    assert seen("GSETTINGS_SCHEMA_DIR") == "/srv/own/schemas"                # not under the AppImage's folder: kept


def test_no_absolute_appdir_changes_nothing_but_the_library_path(monkeypatch):
    # Catches a repair keyed on a relative or empty APPDIR (it would drop entries relative to the current folder).
    for appdir in ("", "relative/mount"):                                    # neither names a folder
        as_apprun_left_it(monkeypatch, appdir)                               # the same lists
        env.clean_library_path()                                             # the repair
        assert seen("PATH") == f"{APPDIR}:{APPDIR}/usr/sbin:/usr/local/bin:/usr/bin"  # untouched
        assert seen("XDG_DATA_DIRS") == f"{APPDIR}/usr/share/:/srv/own/share:/usr/share/"  # untouched
        assert seen("LD_LIBRARY_PATH") == f"{APPDIR}/usr/lib"                # its own repair: the parent's value back


def test_from_source_the_appdir_is_not_read(monkeypatch):
    # Catches a repair that edits the run from source's environment (an APPDIR there is someone else's).
    as_apprun_left_it(monkeypatch)                                           # the same environment
    monkeypatch.setattr(self_exec, "is_packaged", lambda: False)             # but from source
    env.clean_library_path()                                                 # nothing to do
    assert seen("PATH") == f"{APPDIR}:{APPDIR}/usr/sbin:/usr/local/bin:/usr/bin"  # untouched
    assert seen("GSETTINGS_SCHEMA_DIR") == f"{APPDIR}/usr/share/glib-2.0/schemas"  # untouched
