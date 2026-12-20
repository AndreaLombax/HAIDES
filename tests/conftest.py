"""Shared test setup: a `claude` that fails is first on the PATH, and browser tests need `--e2e` (and the
tests with real sessions `--e2e-real` as well).

A test that would start a session therefore fails instead of starting one. The fake is installed when this file is
imported, before any test module, and removed when the run ends.
"""
import os                                                                    # the PATH, removing the fake
import signal                                                                # the bound of a test that waits too long
import tempfile                                                              # the fake's own folder
from pathlib import Path                                                     # files

import pytest                                                                # the autouse bound

FAKE_CLAUDE = "#!/bin/sh\necho 'a test tried to start claude: refused by tests/conftest.py' >&2\nexit 97\n"


def _install_fake_claude() -> Path:
    """Write the failing `claude` into a folder of its own and put that folder first on the PATH."""
    folder = Path(tempfile.mkdtemp(prefix="ade-no-claude-"))                 # outside the repository
    script = folder / "claude"                                               # the name a session would be started by
    script.write_text(FAKE_CLAUDE, encoding="utf-8")                         # it only fails
    script.chmod(0o755)                                                      # executable, so the PATH lookup finds it
    os.environ["PATH"] = f"{folder}{os.pathsep}{os.environ.get('PATH', '')}"  # first: it wins over the real one
    return folder                                                            # kept, to remove it at the end


FAKE_DIR = _install_fake_claude()                                            # at import: before any test module loads


def pytest_addoption(parser) -> None:
    """`--e2e`: collect the tests marked `browser` (they start headless Chrome). `--e2e-real`: also collect the
    tests marked `real`, which start real Claude Code sessions in a throwaway folder (on a
    person's go). `--shots DIR`: the browser tests save their screenshots there instead of a temporary folder."""
    parser.addoption("--e2e", action="store_true", default=False,            # off by default: the verifier's first line
                     help="collect the tests marked `browser` (headless Chrome over the fake app)")
    parser.addoption("--e2e-real", action="store_true", default=False,       # never in the verifier
                     help="also collect the tests marked `real` (real Claude Code sessions, on a person's go)")
    parser.addoption("--shots", default=None,                                # where a person wants the pictures
                     help="a folder for the browser tests' screenshots (default: the test's temporary folder)")


def pytest_collection_modifyitems(config, items) -> None:
    """Without `--e2e` a test marked `browser` is deselected; without `--e2e-real` a test marked `real` is
    deselected: not collected, and not reported as passed or left out."""
    browser, real = config.getoption("--e2e"), config.getoption("--e2e-real")  # what was asked for
    dropped = [item for item in items if (item.get_closest_marker("browser") is not None and not browser)
               or (item.get_closest_marker("real") is not None and not real)]  # what was not
    if dropped:                                                              # say so in the summary line
        config.hook.pytest_deselected(items=dropped)                         # counted as deselected
        items[:] = [item for item in items if item not in dropped]           # the run goes on without them


BOUND_S = {"real": 1800, "browser": 300}                                     # seconds a test may take; else 60


@pytest.fixture(autouse=True)
def bounded(request):
    """A test that waits for something that never comes fails after its bound instead of hanging the suite
    (a fake clock's wait has no end of its own). SIGALRM raises in the test's own thread."""
    bound = next((s for marker, s in BOUND_S.items() if request.node.get_closest_marker(marker)), 60)  # by marker

    def expire(_signum, _frame):
        """The bound is reached."""
        raise TimeoutError(f"the test took more than {bound} s: something it waits for never came")
    previous = signal.signal(signal.SIGALRM, expire)                         # this test's handler
    signal.alarm(bound)                                                      # armed
    yield                                                                    # the test
    signal.alarm(0)                                                          # disarmed
    signal.signal(signal.SIGALRM, previous)                                  # as it was


def pytest_unconfigure(config) -> None:
    """Remove the fake `claude` and its folder when the run ends."""
    script = FAKE_DIR / "claude"                                             # the one file of that folder
    if script.exists():                                                      # a second call finds nothing
        os.remove(script)                                                    # the file
        os.rmdir(FAKE_DIR)                                                   # then its now empty folder
