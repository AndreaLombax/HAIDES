"""The browser harness removes a test's Chrome profile where the Flatpak really keeps it (`tests/e2e/cdp.py`): its
sandbox maps `/tmp` to `$XDG_RUNTIME_DIR/.flatpak/com.google.Chrome/tmp`, a memory-backed folder nobody empties. On
a day of browser checks, its profiles fill it (3 GB measured) and no Flatpak app can start.
"""
from pathlib import Path                                                     # the folders

from tests.e2e.cdp import remove_sandbox_copy, sandbox_copy                  # the two functions under test

APP_TMP = (".flatpak", "com.google.Chrome", "tmp")                           # the sandbox's /tmp under a runtime folder


def test_a_profile_under_tmp_lies_in_the_sandboxs_own_tmp():
    """`/tmp/a/b` given to the Flatpak is `<runtime>/.flatpak/com.google.Chrome/tmp/a/b` on the host."""
    # Catches: a wrong mapping, which would remove nothing, or something else.
    profile = Path("/tmp/pytest-of-someone/pytest-7/test_x0/chrome-profile")  # as a test gives it
    assert sandbox_copy(profile, "/run/user/7") == Path(
        "/run/user/7/.flatpak/com.google.Chrome/tmp/pytest-of-someone/pytest-7/test_x0/chrome-profile")
    assert sandbox_copy(Path("/var/data/profile"), "/run/user/7") is None    # outside /tmp: it lies where given
    assert sandbox_copy(Path("/tmp"), "/run/user/7") is None                 # /tmp itself is no profile
    assert sandbox_copy(profile, "") is None                                 # no runtime folder: nothing to map


def test_the_profile_goes_and_only_the_folders_it_left_empty(tmp_path):
    """The profile is removed with what it holds; the folders above it go only while empty; the sandbox's /tmp and
    a neighbour's profile stay."""
    # Catches: a profile left behind (the leak), a neighbour's profile removed, the sandbox's /tmp removed.
    runtime = tmp_path / "runtime"                                           # a made-up runtime folder
    profile = Path("/tmp/pytest-of-someone/pytest-7/test_x0/chrome-profile")  # as a test gives it
    copy = runtime.joinpath(*APP_TMP, "pytest-of-someone", "pytest-7", "test_x0", "chrome-profile")  # where it lies
    (copy / "Default").mkdir(parents=True)                                   # a profile with content
    (copy / "Default" / "Cookies").write_bytes(b"x" * 10)                    # a file of it
    neighbour = runtime.joinpath(*APP_TMP, "pytest-of-someone", "pytest-7", "test_y0", "chrome-profile")  # another test's
    neighbour.mkdir(parents=True)                                            # still in use
    remove_sandbox_copy(profile, str(runtime))                               # this test's own
    assert not copy.exists() and not copy.parent.exists()                    # the profile, and `test_x0` left empty
    assert neighbour.is_dir()                                                # the neighbour's stays, so `pytest-7` does
    remove_sandbox_copy(Path("/tmp/pytest-of-someone/pytest-7/test_y0/chrome-profile"), str(runtime))  # the last one
    assert runtime.joinpath(*APP_TMP).is_dir()                               # the sandbox's /tmp itself stays
    assert list(runtime.joinpath(*APP_TMP).iterdir()) == []                  # and nothing of ours is left in it
    remove_sandbox_copy(profile, str(runtime))                               # already gone: passed over, no error
