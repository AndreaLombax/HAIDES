"""Shared by the tests of the app that starts with the desktop, without a window.

Every such test runs in folders of its own: `HOME` and the three XDG folders point under the test's
`tmp_path` before anything reads them, so no test can reach the person's backend, control file or autostart folder.
A child process gets an explicit environment built here (the PATH, the failing `claude` of `tests/conftest.py`
first, and those folders), never this process's as it is. Waits are bounded at 30 s and an end state is read after
the process exited.
"""
from __future__ import annotations

import asyncio                                                               # the fake app's process
import os                                                                    # the PATH a child gets
import signal                                                                # how a fake app is ended
import sys                                                                   # this interpreter
import time                                                                  # a bounded wait
from pathlib import Path                                                     # folders

REPO = Path(__file__).resolve().parents[1]                                   # the repository's root
FOLDERS = {"HOME": "home", "XDG_CONFIG_HOME": "config", "XDG_DATA_HOME": "data", "XDG_RUNTIME_DIR": "run"}
BOUND_S = 30.0                                                               # a start on a loaded machine stays under it
ADDRESS = "ADDRESS "                                                         # the fake app's line when a window opens


def own_folders(monkeypatch, root: Path) -> "dict[str, str]":
    """Point `HOME` and the XDG folders at folders under `root` (not made: what writes makes them) and drop the
    calling session's id and Claude Code's config variable; the values set, by name."""
    values = {name: str(root / folder) for name, folder in FOLDERS.items()}  # the test's own
    for name, value in values.items():                                       # each variable
        monkeypatch.setenv(name, value)                                      # restored after the test
    for name in ("CLAUDE_CODE_SESSION_ID", "CLAUDE_CONFIG_DIR"):             # a script, with no config of its own
        monkeypatch.delenv(name, raising=False)                              # restored after the test
    return values                                                            # read by the test


def child_env(folders: "dict[str, str]") -> "dict[str, str]":
    """A child's whole environment: the PATH (the failing `claude` first) and the test's folders; nothing else."""
    return {"PATH": os.environ["PATH"], **folders}                           # explicit, never os.environ as it is


def control_path(folders: "dict[str, str]") -> Path:
    """Where a backend over these folders writes its control file (`$XDG_RUNTIME_DIR/haides/control.json`)."""
    return Path(folders["XDG_RUNTIME_DIR"]) / "haides" / "control.json"         # its usual place


async def fake_app(env: "dict[str, str]", *scenes: str):
    """The fake app with these scenes, in the repository's root, with `env` alone; its output and error piped."""
    args = [arg for scene in scenes for arg in ("--scene", scene)]           # each scene asked for
    return await asyncio.create_subprocess_exec(sys.executable, "-m", "tests.fakes.app", *args, cwd=str(REPO),
                                                env=env, stdout=asyncio.subprocess.PIPE,
                                                stderr=asyncio.subprocess.PIPE)  # nothing inherited but the cwd


async def line(stream) -> str:
    """The next line of a stream, within the bound."""
    return (await asyncio.wait_for(stream.readline(), BOUND_S)).decode().rstrip("\n")  # a failure, not a hang


async def appears(path: Path, bound_s: float = BOUND_S) -> bool:
    """True once `path` exists, within `bound_s`."""
    end = time.monotonic() + bound_s                                         # bounded
    while time.monotonic() < end and not path.exists():                      # not yet
        await asyncio.sleep(0.05)                                            # a pause
    return path.exists()                                                     # seen, or not


async def ended(app, sig: int = signal.SIGTERM) -> "tuple[int, str, str]":
    """Send `sig` to the fake app (by its pid: never another worker's), then its exit code and the rest of its
    standard output and error, read after it exited."""
    app.send_signal(sig)                                                     # this run's own process
    out, err = await asyncio.wait_for(app.communicate(), BOUND_S)            # whole, after the end
    return app.returncode, out.decode(), err.decode()                        # read by the test


async def never_left(app) -> None:
    """A fake app still running at the end of a test is killed and reaped."""
    if app.returncode is None:                                               # still there
        app.kill()                                                           # this run's own process
        await app.wait()                                                     # reaped


def reaped(pid: int, bound_s: float = BOUND_S) -> "int | None":
    """Wait for a child of this process (started by an adapter here) to end: its exit status as `waitpid` gives it,
    or None when another reaper took it first."""
    end = time.monotonic() + bound_s                                         # bounded
    while time.monotonic() < end:                                            # not yet
        try:
            done, status = os.waitpid(pid, os.WNOHANG)                       # without blocking
        except ChildProcessError:                                            # reaped elsewhere (subprocess's own list)
            return None                                                      # ended all the same
        if done:                                                             # ended now
            return os.waitstatus_to_exitcode(status)                         # -15 for a SIGTERM
        time.sleep(0.05)                                                     # a pause
    raise TimeoutError(f"process {pid} did not end within {bound_s} s")     # a failure, not a hang
