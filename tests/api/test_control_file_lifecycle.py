"""The control file follows the backend: written once it serves, with its own port, token and pid, mode 0600;
removed when it ends. The fake app in its own process, with the scene `control` saying where the file goes."""
import asyncio                                                               # the fake app's process
import json                                                                  # the file
import signal                                                                # the end
import stat                                                                  # the file's mode
import sys                                                                   # this interpreter
import time                                                                  # a bounded wait
from pathlib import Path                                                     # the repository, the file

from tests.fakes.scenes.control import LINE                                  # the scene's line on standard error

REPO = Path(__file__).resolve().parents[2]                                   # the repository's root


async def appears(path: Path, bound_s: float = 10.0) -> bool:
    """True once `path` exists, within `bound_s`."""
    end = time.monotonic() + bound_s                                         # bounded: a failure, not a hang
    while time.monotonic() < end and not path.exists():                      # not yet
        await asyncio.sleep(0.05)                                            # a pause
    return path.exists()                                                     # seen, or not


def test_written_while_serving_and_removed_at_the_end():
    # Catches: a backend that serves with no control file (`ade <command>` would say «no backend»), one that writes
    # another port, token or pid, a file other accounts can read, or one left behind after the end (a stale file).
    async def body():
        app = await asyncio.create_subprocess_exec(sys.executable, "-m", "tests.fakes.app", "--scene", "control",
                                                   cwd=str(REPO), stdout=asyncio.subprocess.PIPE,
                                                   stderr=asyncio.subprocess.PIPE)  # the real launcher over the fakes
        try:
            said = (await asyncio.wait_for(app.stderr.readline(), 20)).decode().split()  # `CONTROL <path>`
            assert said[0] == LINE, said                                     # the scene ran first
            path = Path(said[1])                                             # where the backend writes it
            address = (await asyncio.wait_for(app.stdout.readline(), 20)).decode().split(" ", 1)[1].strip()
            port = int(address.split(":")[2].split("/")[0])                  # `http://127.0.0.1:<port>/<code>`
            assert await appears(path), "no control file while the backend serves"
            held = json.loads(path.read_text(encoding="utf-8"))              # what a client reads
            assert sorted(held) == ["address", "pid", "token"]               # nothing else
            assert held["address"] == f"http://127.0.0.1:{port}" and held["pid"] == app.pid  # this backend
            assert held["token"] and held["token"] not in address            # never the code's address
            assert stat.S_IMODE(path.stat().st_mode) == 0o600                # the person's alone
            app.send_signal(signal.SIGTERM)                                  # Ctrl+C's twin
            assert await asyncio.wait_for(app.wait(), 15) == 0               # a clean end
            assert not path.exists()                                         # removed with the backend
        finally:
            if app.returncode is None:                                       # never left behind
                app.kill()                                                   # killed
                await app.wait()                                             # reaped
    asyncio.run(body())
