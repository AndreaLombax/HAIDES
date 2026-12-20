"""Shared by the checks of the shell's mode: a backend started as a shell starts it (`python -m ade
--shell`, or the fake app with the scene `parent`), with its standard input a pipe the check holds, played by the
check as the parent.

Every such backend runs over `tests/desktop_rig.own_folders` and `child_env` (the test's own folders, the failing
`claude` first on the PATH, no `CLAUDE_CONFIG_DIR`), plus `SHELL` set to a stand-in written in the test's folder: an
absolute `SHELL` is taken as given, so the person's own shell is never run. No value of the environment is printed.
"""
from __future__ import annotations

import asyncio                                                               # the processes
import http.client                                                           # the address, fetched once
import sys                                                                   # this interpreter
from pathlib import Path                                                     # the stand-in shell

from tests.desktop_rig import ADDRESS, BOUND_S, REPO, child_env              # the rig of a backend in a process

NO_BLOCK = "#!/bin/sh\n: > {mark}\nexit 0\n"                                 # a shell that prints no block: touches a file


def stand_in_shell(folder: Path, text: str = NO_BLOCK) -> "tuple[Path, Path]":
    """Write the stand-in shell `folder/shell` (its text formatted with `mark`, the file it touches); its path and
    the mark's."""
    folder.mkdir(parents=True, exist_ok=True)                                # the test's own
    shell, mark = folder / "shell", folder / "shell-ran"                     # the program; the proof it ran
    shell.write_text(text.format(mark=mark), encoding="utf-8")               # as given
    shell.chmod(0o755)                                                       # run by its absolute path
    return shell, mark                                                       # read by the test


def shell_env(folders: "dict[str, str]", shell: Path, **extra: str) -> "dict[str, str]":
    """A child's whole environment: `child_env`, the stand-in `SHELL`, and `extra` (a PATH of the test's own)."""
    return {**child_env(folders), "SHELL": str(shell), **extra}              # explicit, never os.environ as it is


async def started(env: "dict[str, str]", *argv: str, stdin=asyncio.subprocess.PIPE):
    """`python <argv>` in the repository's root with `env` alone; its standard input a pipe held by the check."""
    return await asyncio.create_subprocess_exec(sys.executable, *argv, cwd=str(REPO), env=env, stdin=stdin,
                                                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)


async def next_address(stream) -> str:
    """The url of the next `ADDRESS` line, within the bound; other lines (the launcher's own) are passed over."""
    while True:                                                              # until one comes
        raw = await asyncio.wait_for(stream.readline(), BOUND_S)             # a failure, not a hang
        if not raw:                                                          # the stream ended first
            raise AssertionError("standard output ended before an ADDRESS line")  # said
        if raw.decode().startswith(ADDRESS):                                 # the one kind the parent reads
            return raw.decode().rstrip("\n")[len(ADDRESS):]                  # the address


def fetched(url: str) -> "tuple[int, str, int]":
    """GET the one-time address, then where it sends to: (first status, its Location, second status)."""
    host_port, path = url.split("://", 1)[1].split("/", 1)                   # `127.0.0.1:<port>`, `<code>`
    host, port = host_port.split(":")                                        # the loopback and its port
    first = http.client.HTTPConnection(host, int(port), timeout=BOUND_S)     # the Host header names the port
    first.request("GET", f"/{path}")                                         # the code, traded once
    answer = first.getresponse()                                             # a redirect to the page
    location, status = answer.getheader("Location", ""), answer.status       # where, and how
    answer.read(), first.close()                                             # done with it
    second = http.client.HTTPConnection(host, int(port), timeout=BOUND_S)    # the page itself
    second.request("GET", location)                                          # under the secret
    page = second.getresponse()                                              # the page
    page.read(), second.close()                                              # done with it
    return status, location, page.status                                     # read by the test


async def ended_by_eof(app) -> "tuple[int, str, str]":
    """Close the parent's end of standard input; the exit code and the rest of both streams, after the end."""
    app.stdin.close()                                                        # the shell's window closed
    out, err = await asyncio.wait_for(app.communicate(), BOUND_S)            # whole, after the end
    return app.returncode, out.decode(), err.decode()                        # read by the test
