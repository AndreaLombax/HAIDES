"""`python -m ade` says what it did: once the window was asked for, one line on standard output names the loopback
port, whether the window was opened (with the reason when not) and that Ctrl+C there ends ade while the sessions keep
running. Never the secret, the token or the one-time code, nor an address that holds one. In process over the fakes,
and once with the fake app in its own process, where the browser tests' `ADDRESS` line stays the first."""
import asyncio                                                               # the fake app's process
import io                                                                    # standard output, in memory
import signal                                                                # the fake app's end
import sys                                                                   # this interpreter
from pathlib import Path                                                     # the repository

import aiohttp                                                               # the code traded for the secret
import pytest                                                                # the error that still ends the start

from ade import launcher                                                     # under test
from ade.adapters.browser import BrowserError                                # a window that could not be opened
from tests.fakes.app import fake_adapters                                    # a fake for every adapter

REPO = Path(__file__).resolve().parents[2]                                   # the repository's root
PORT = 43117                                                                 # a made-up bound port


class RefusingBrowser:
    """A browser that cannot open the window and says so with the address it was given (the code inside it)."""

    def __init__(self):
        """Nothing asked yet."""
        self.asked: list[str] = []                                           # the addresses it was given

    def open_window(self, url: str) -> None:
        """Refuse, naming the address, as a check of the real adapter does."""
        self.asked.append(url)                                               # kept for the test
        raise BrowserError(f"no browser could be started for {url!r}")      # the address in the reason


def secrets_of(backend) -> "list[str]":
    """Every value the line must never hold: the secret, the token, each one-time code minted so far."""
    return [backend.access.secret, backend.access.token, *backend.access.codes]  # the codes are still alive


def test_the_line_names_the_port_and_never_the_secret_or_the_code(tmp_path):
    """The window opened: one line with the port of 127.0.0.1, `opened`, Ctrl+C and the sessions kept running."""
    backend = launcher.build(fake_adapters(tmp_path))                        # the fakes
    backend.access.port, out = PORT, io.StringIO()                           # bound; standard output in memory
    launcher.open_window_and_say(backend, out)                               # what `run` does after the start
    line = out.getvalue()                                                    # what the person reads
    code = backend.adapters.browser.opened[-1].rsplit("/", 1)[1]             # the code the window was opened on
    assert line.count("\n") == 1 and line.endswith("\n")                     # one line
    assert f"127.0.0.1, port {PORT}" in line and "window was opened" in line, line  # where, and the window
    assert "Ctrl+C" in line and "sessions keep running" in line, line        # how it ends, and what survives
    assert code and all(value not in line for value in [code, *secrets_of(backend)]), line  # never one of them
    assert "http" not in line and "/" not in line, line                      # no address at all


def test_a_window_that_could_not_be_opened_is_said_with_its_reason_and_still_ends_the_start(tmp_path):
    """The browser refused: the line says so with the reason, cut of the code it carried; the error still ends the
    start, as before."""
    adapters = fake_adapters(tmp_path)                                       # the fakes
    adapters.browser = RefusingBrowser()                                     # no window can be opened
    backend = launcher.build(adapters)                                       # wired over it
    backend.access.port, out = PORT, io.StringIO()                           # bound; standard output in memory
    with pytest.raises(BrowserError):                                        # the backend's fate is today's
        launcher.open_window_and_say(backend, out)                           # asked, refused
    line, code = out.getvalue(), adapters.browser.asked[-1].rsplit("/", 1)[1]  # what was said; the refused code
    assert line.count("\n") == 1 and f"127.0.0.1, port {PORT}" in line, line  # one line, where
    assert "could not be opened" in line and "no browser could be started" in line, line  # that, and why
    assert all(value not in line for value in [code, *secrets_of(backend)]), line  # never one of them
    assert "http" not in line, line                                          # nor the address that held the code


def test_the_fake_apps_address_stays_first_and_the_launchers_line_follows():
    """In its own process: line 1 is still `ADDRESS …` (the browser tests read it); line 2 is the launcher's, with
    the port and neither the code nor the secret the code is traded for."""
    async def body():
        app = await asyncio.create_subprocess_exec(sys.executable, "-m", "tests.fakes.app", cwd=str(REPO),
                                                   stdout=asyncio.subprocess.PIPE)  # the real launcher, the fakes
        try:
            first = (await asyncio.wait_for(app.stdout.readline(), 20)).decode()  # the address
            second = (await asyncio.wait_for(app.stdout.readline(), 20)).decode()  # the launcher's line
            url = first.split(" ", 1)[1].strip()                             # `http://127.0.0.1:<port>/<code>`
            async with aiohttp.ClientSession() as http:                      # the code, traded once
                secret = (await http.get(url, allow_redirects=False)).headers["Location"].strip("/")
            app.send_signal(signal.SIGTERM)                                  # Ctrl+C's twin
            assert await asyncio.wait_for(app.wait(), 15) == 0               # a clean end
            return first, second, url, secret                                # read below
        finally:
            if app.returncode is None:                                       # never left behind
                app.kill()                                                   # killed
                await app.wait()                                             # reaped
    first, second, url, secret = asyncio.run(body())                         # one run
    port, code = url.rsplit(":", 1)[1].split("/", 1)                          # from the address
    assert first.startswith("ADDRESS http://127.0.0.1:"), first              # unchanged, first
    assert f"port {port}" in second and "http" not in second, second         # the launcher's, with no address
    assert secret and code not in second and secret not in second, second    # neither value
