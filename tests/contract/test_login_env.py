"""Contract of `adapters.login_env`, always on stand-in shells written by the check in its own folder
(never the person's shell): one that runs the adapter's own script with `/bin/sh` after setting two made-up names, one
that prints a banner around it, one that fails after it, one that prints nothing of it, one that never ends, one that
cannot start. The process's environment handed in is made up too; no value of the real one is read or shown."""
import asyncio                                                               # the adapter is async
from pathlib import Path                                                     # the stand-ins

import pytest                                                                # parametrised stand-ins

from ade.adapters.login_env import SCRIPT, login_environment                 # under test
from ade.model.login_env import SHELL_OWN                                    # names never taken
from tests.fakes.log import FakeLog                                          # what is said

RUNS = 'printf "%s\\n" "$@" > {args}\nexport MADE_UP_LOGIN=from-the-shell PATH="/made-up/login/bin:$PATH"\n' \
       'shift 3\n/bin/sh -c "$1"\n'                                          # records its words, then the script
SHELLS = {                                                                   # name → the stand-in's body
    "block": RUNS,                                                           # the script, run as a shell would
    "banner": "echo 'Welcome to a made-up host'\n" + RUNS + "echo 'made-up goodbye'\n",  # words around the block
    "fails_after": RUNS + "exit 3\n",                                        # a start file whose last line fails
    "no_block": "echo 'made-up words, no block'\n",                          # never prints the block
    "sleeper": "exec sleep 30\n",                                            # never answers (`exec`: no child)
}


def stand_in(tmp_path: Path, name: str) -> "tuple[str, Path]":
    """The stand-in shell `name`, written in the test's folder; its path, and where it records its words."""
    path, args = tmp_path / f"shell-{name}", tmp_path / f"args-{name}"      # the program; its words
    path.write_text("#!/bin/sh\n" + SHELLS[name].format(args=args), encoding="utf-8")  # as given
    path.chmod(0o755)                                                        # run by its absolute path
    return str(path), args                                                   # read by the test


def own_environment(tmp_path: Path) -> "dict[str, str]":
    """The process's environment, made up: a PATH with the system's folders, a home of the test's."""
    return {"PATH": "/usr/bin:/bin", "HOME": str(tmp_path / "home"), "XDG_RUNTIME_DIR": str(tmp_path / "run")}


@pytest.mark.parametrize("name", ["block", "banner", "fails_after"])
def test_the_shells_block_is_read_and_merged(name, tmp_path):
    # Catches: the login shell's PATH put behind the process's (the wrong `claude` first), a name the process lacks
    # left out, a banner read as variables, a block thrown away because a start file failed, or the shell
    # run as a non-interactive one (on this machine `~/.local/bin` comes from the interactive start files).
    shell, args = stand_in(tmp_path, name)                                   # the stand-in
    own, log = own_environment(tmp_path), FakeLog()                          # made up; what is said
    got = asyncio.run(login_environment(shell, own, log))                    # under test
    assert args.read_text(encoding="utf-8").splitlines()[:3] == ["-l", "-i", "-c"]  # an interactive login shell
    assert got["PATH"] == "/made-up/login/bin:/usr/bin:/bin" and got["MADE_UP_LOGIN"] == "from-the-shell"
    assert got["HOME"] == own["HOME"] and got["XDG_RUNTIME_DIR"] == own["XDG_RUNTIME_DIR"]  # the process's kept
    assert not set(got) & SHELL_OWN                                          # the shell's own process left out
    (kind, fields), = log.events                                             # one event
    assert kind == "start.login_environment" and fields["state"] == "read" and fields["count"] >= 4


def test_the_script_names_the_markers_and_env_inside_the_shell_only():
    # Catches: a script that does not print the markers the model reads, or prints the environment line by line.
    assert SCRIPT.startswith("printf '%s\\n' ade-login-environment-") and "; env -0; " in SCRIPT


@pytest.mark.parametrize("name, bound_s, max_bytes, reason", [
    ("no_block", 5.0, 256 * 1024, "it printed no environment block (exit code 0)"),
    ("sleeper", 0.3, 256 * 1024, "the shell gave no answer within 0.3 s"),
    ("block", 5.0, 64, "its output passed 64 bytes (exit code 0)"),
    ("missing", 5.0, 256 * 1024, "the shell could not start (FileNotFoundError)"),
])
def test_a_shell_that_gives_nothing_readable_leaves_the_process_environment(name, bound_s, max_bytes, reason,
                                                                            tmp_path):
    # Catches: a backend that does not start, or starts with an empty or half environment, because the person's
    # shell hung, failed or printed something else; or a log line that shows the shell's path or a value.
    shell = str(tmp_path / "no-such-shell") if name == "missing" else stand_in(tmp_path, name)[0]
    own, log = own_environment(tmp_path), FakeLog()                          # made up; what is said
    got = asyncio.run(login_environment(shell, own, log, timeout_s=bound_s, max_bytes=max_bytes))
    assert got == own and got is not own                                     # as it is, a copy
    assert log.events == [("start.login_environment", {"state": "unread", "reason": reason})]  # once, no value
