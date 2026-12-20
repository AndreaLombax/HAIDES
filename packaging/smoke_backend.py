"""The frozen backend's smoke: `python packaging/smoke_backend.py [--without-web]` on the host.

It runs the frozen folder `packaging/out/dist/backend` in a STOCK Ubuntu 22.04 (by digest, nothing installed: a
library the build image holds and the folder lacks would resolve there, not here), `--network none`, as the
unprivileged `nobody`, everything mounted read-only (the worktree at /src, packaging/out at /out), its own folders
in the container's /tmp, no `claude` on its PATH and a stand-in `SHELL`. The checks themselves run inside, by this
same file (`--inside`), on a copy of the build image's interpreter kept under packaging/out/cache (it is never on a
search path of the backend). The first thing that is not so ends it with exit code 1 and one line saying what.

`--without-web` runs it on a copy of the folder with `_internal/ade/web` left out, made in the container's /tmp:
the smoke's own failure, seen on purpose (it must fail at the page's fetch).
"""
from __future__ import annotations

import ast                                                                   # HELPERS, read without importing ade
import hashlib                                                               # the listing's executable
import http.client                                                           # the page, fetched
import importlib.util                                                        # smoke_launcher.py, by its path
import json                                                                  # `ade state`'s answer
import os                                                                    # the runtime folder's mode
import queue                                                                 # lines read by a thread
import shutil                                                                # the folder without its page
import socket                                                                # the loopback check
import subprocess                                                            # podman; the backend
import sys                                                                   # the exit code
import threading                                                             # a bounded read of a pipe
import time                                                                  # the bounds
from pathlib import Path                                                     # the tree

REPO = Path(__file__).resolve().parents[1]                                   # the repository's root (host side)
OUT = REPO / "packaging" / "out"                                             # mounted read-only at /out
STOCK = "docker.io/library/ubuntu@sha256:b000e69a50ff940390233025e7a337fb8469b509e2334fa4d018ac30f3e18cdb"  # 22.04
IMAGE = "localhost/ade-build:jammy"                                          # where the interpreter is copied from
PYTHON = "/out/cache/smoke-python/bin/python3"                               # that copy, inside
BACKEND, LISTING = Path("/out/dist/backend"), Path("/out/dist/backend.listing")  # inside the container
WORK = Path("/tmp/smoke")                                                    # the smoke's own folders
BOUND_S = 30.0                                                               # every wait, at most
ADDRESS = "ADDRESS "                                                         # the shell's line
# The stand-in shell: says whether its library path names the frozen folder
STAND_IN = """#!/bin/sh
# The smoke's stand-in for the person's shell: it prints no environment block, and says whether the library path it
# was given names the frozen folder (task 12f2cc, H1).
case ":${{LD_LIBRARY_PATH:-}}:" in
  *{backend}*) echo "dirty LD_LIBRARY_PATH=$LD_LIBRARY_PATH" >> {saw} ;;
  *) echo "clean LD_LIBRARY_PATH=${{LD_LIBRARY_PATH:-<unset>}}" \
          "LD_LIBRARY_PATH_ORIG=${{LD_LIBRARY_PATH_ORIG:-<unset>}}" >> {saw} ;;
esac
exit 0
"""


class SmokeFailed(AssertionError):
    """The first thing that is not so: its message says what."""


def host(without_web: bool) -> int:
    """The container: stock 22.04, no network, `nobody`, the two mounts read-only; this file run inside."""
    if not (OUT / "cache" / "smoke-python" / "bin" / "python3").exists():   # the interpreter's copy, once
        (OUT / "cache").mkdir(parents=True, exist_ok=True)                  # a fresh worktree has none
        # A throwaway container that copies the build image interpreter under /out/cache
        copy = ["podman", "run", "--rm", "--http-proxy=false", "--network=none", "--security-opt", "label=disable",
                "-v", f"{OUT}:/out", IMAGE, "cp", "-a", "/opt/python", "/out/cache/smoke-python"]
        if subprocess.run(copy, check=False).returncode:                     # could not copy it
            return 1                                                         # said by podman
    line = ["podman", "run", "--rm", "--http-proxy=false", "--network=none", "--security-opt", "label=disable",
            "--user", "65534:65534", "-v", f"{REPO}:/src:ro", "-v", f"{OUT}:/out:ro", STOCK,
            PYTHON, "-I", "/src/packaging/smoke_backend.py", "--inside"]     # this file, inside
    # This file inside, with the deliberate failure when asked; its exit code
    return subprocess.run([*line, *(["--without-web"] if without_web else [])], check=False).returncode


class Lines:
    """A process's output read line by line by a thread, so that each wait is bounded."""

    def __init__(self, stream):
        """Start reading `stream` (a binary pipe) until it ends."""
        self.queue: queue.Queue = queue.Queue()                              # lines, then None at the end
        threading.Thread(target=self._read, args=(stream,), daemon=True).start()  # never joined: the process ends it

    def _read(self, stream) -> None:
        """Every line of `stream`, then None."""
        for raw in iter(stream.readline, b""):                               # until the end
            self.queue.put(raw.decode(errors="replace").rstrip("\n"))        # one line
        self.queue.put(None)                                                 # the end

    def next_address(self, what: str) -> str:
        """The url of the next `ADDRESS` line within the bound; `SmokeFailed` saying `what` otherwise."""
        end = time.monotonic() + BOUND_S                                     # bounded
        while time.monotonic() < end:                                        # not yet past it
            try:
                line = self.queue.get(timeout=max(0.1, end - time.monotonic()))  # the next line
            except queue.Empty:                                              # nothing more within the bound
                break                                                        # failed below
            if line is None:                                                 # the output ended first
                # The output ended: the backend is gone
                raise SmokeFailed(f"{what}: standard output ended before an ADDRESS line")
            if line.startswith(ADDRESS):                                     # the one kind the shell reads
                return line[len(ADDRESS):]                                   # the address
        # Past the bound with no address
        raise SmokeFailed(f"{what}: no ADDRESS line within {BOUND_S:.0f} s")


def loopback() -> None:
    """127.0.0.1 can be bound under `--network none` (podman's manual does not say)."""
    try:
        with socket.socket() as probe:                                       # a TCP socket
            probe.bind(("127.0.0.1", 0))                                     # any port
    except OSError as error:                                                 # no loopback
        # No loopback: said in its own words
        raise SmokeFailed(f"the loopback cannot be bound in this container: {error}") from None
    print("smoke: the loopback 127.0.0.1 can be bound with --network none")  # said


def helper_modules() -> list[str]:
    """The helpers' modules, read from ade/adapters/self_exec.py's HELPERS (a literal tuple)."""
    tree = ast.parse(Path("/src/ade/adapters/self_exec.py").read_text(encoding="utf-8"))  # never imported
    for node in tree.body:                                                   # its statements
        if isinstance(node, ast.AnnAssign) and getattr(node.target, "id", "") == "HELPERS":  # the tuple
            return [module for _name, module in ast.literal_eval(node.value)]  # (name, module) pairs
    raise SmokeFailed("HELPERS not found in ade/adapters/self_exec.py")      # the contract moved


def listing(backend: Path) -> None:
    """The bundle's own listing names a lexer Pygments imports by name and every helper; it is this folder's."""
    lines = LISTING.read_text(encoding="utf-8").splitlines()                 # written by the build's `backend` step
    executable = hashlib.sha256((backend / "ade").read_bytes()).hexdigest()  # the folder's executable
    if not lines or lines[0] != f"# ade sha256 {executable}":                # another build's listing
        # A listing of another build
        raise SmokeFailed("the listing is not this folder's (its executable's hash differs): run the backend step")
    names = {line.strip() for line in lines[1:]}                             # one module per line
    for module in ["pygments.lexers.python", *helper_modules()]:             # imported by name at run time
        if module not in names:                                              # not in the archive
            raise SmokeFailed(f"the bundle's listing has no {module}")       # said
    print(f"smoke: the listing holds pygments.lexers.python and {', '.join(helper_modules())}")  # said


def folders(backend: Path) -> dict[str, str]:
    """The smoke's own folders and the backend's whole environment: no `claude` on its PATH, the stand-in SHELL."""
    values = {"HOME": WORK / "home", "XDG_CONFIG_HOME": WORK / "config", "XDG_DATA_HOME": WORK / "data",
              "XDG_RUNTIME_DIR": WORK / "run"}                               # the app's folders, its own
    for path in [*values.values(), WORK / "watched"]:                        # each made
        path.mkdir(parents=True, exist_ok=True)                              # in the container's /tmp
    os.chmod(values["XDG_RUNTIME_DIR"], 0o700)                               # a runtime folder's mode
    shell = WORK / "shell"                                                   # the stand-in
    # The stand-in, naming this folder and the file it writes
    shell.write_text(STAND_IN.format(backend=backend, saw=WORK / "shell-saw"), encoding="utf-8")
    shell.chmod(0o755)                                                       # run by its absolute path
    # The whole environment: no claude on the PATH, the stand-in SHELL, the smoke folders
    env = {"PATH": "/usr/bin:/bin", "SHELL": str(shell), **{k: str(v) for k, v in values.items()}}
    if shutil.which("claude", path=env["PATH"]):                             # a claude would be found
        raise SmokeFailed("a claude is on the smoke's PATH")                 # never
    return env                                                               # explicit, nothing inherited


def get(host_port: str, path: str) -> http.client.HTTPResponse:
    """One GET to the backend (the Host header names its port), read whole."""
    connection = http.client.HTTPConnection(*host_port.split(":"), timeout=BOUND_S)  # 127.0.0.1, port
    connection.request("GET", path)                                          # the request
    answer = connection.getresponse()                                        # its answer
    answer.body = answer.read()                                              # read whole
    connection.close()                                                       # done
    return answer                                                            # status, headers, body


def fetch(url: str) -> None:
    """The one-time address answers: a redirect, the page, one script of ade/web/js, the terminal widget's file."""
    host_port, code = url.split("://", 1)[1].split("/", 1)                   # `127.0.0.1:<port>`, `<code>`
    first = get(host_port, f"/{code}")                                       # traded once
    if first.status != 302:                                                  # not the redirect
        # Not the redirect to the page
        raise SmokeFailed(f"the one-time address answered {first.status}, not 302")
    base = first.getheader("Location", "")                                   # `/<secret>/`
    for path in ("", "js/main.js", "vendor/xterm.mjs"):                      # the page, a module, the widget
        answer = get(host_port, base + path)                                 # under the secret
        if answer.status != 200 or not answer.body:                          # missing or empty
            # Missing or empty
            raise SmokeFailed(f"the page's fetch of /<secret>/{path} answered {answer.status}")
    print("smoke: the address answers: 302, then the page, js/main.js and vendor/xterm.mjs (200)")  # said


def run(argv: list, env: dict, stdin=subprocess.DEVNULL, cwd: str = "/tmp") -> subprocess.CompletedProcess:
    """`argv` with `env` alone, bounded; its result (`SmokeFailed` when it outlives the bound)."""
    try:
        return subprocess.run([str(a) for a in argv], env=env, cwd=cwd, stdin=stdin, capture_output=True,
                              text=True, timeout=BOUND_S, check=False)       # whole
    except subprocess.TimeoutExpired:                                        # it hung
        # Hung past the bound
        raise SmokeFailed(f"{' '.join(str(a) for a in argv[1:])} did not end within {BOUND_S:.0f} s") from None


def verdict(ade: Path, env: dict) -> None:
    """`ade state` answers `{ok, result}` as the client; polled until Claude Code is said absent (read in a task
    after the start), within the bound."""
    end, seen = time.monotonic() + BOUND_S, None                             # bounded; the last answer
    while time.monotonic() < end:                                            # not yet past it
        done = run([ade, "state"], env)                                      # the client
        if done.returncode != 0:                                             # refused or no backend
            # The client failed
            raise SmokeFailed(f"`ade state` ended with {done.returncode}: {done.stderr.strip()[:200]}")
        answer = json.loads(done.stdout)                                     # `{ok, result}`
        if answer.get("ok") is not True:                                     # not an answer
            raise SmokeFailed(f"`ade state` answered {str(answer)[:200]}")   # said
        result = answer["result"]                                            # the pushed state
        seen = ((result.get("rows_problem") or {}).get("kind"),
                ((result.get("terminal") or {}).get("card") or {}).get("kind"))  # the two verdict fields
        if seen == ("claude", "claude-absent"):                              # both say it
            # Both verdict fields say it
            print("smoke: `ade state` answers; rows_problem.kind=claude, terminal.card.kind=claude-absent")
            return                                                           # done
        time.sleep(0.5)                                                      # read again
    # Past the bound without the verdict
    raise SmokeFailed(f"Claude Code was not said absent within {BOUND_S:.0f} s (last: {seen})")


def refusals(ade: Path, env: dict) -> None:
    """A second `--shell` ends with 3 and no address; `--stop` is refused with 1; `ade` alone prints the usage, 2."""
    second = run([ade, "--shell"], env, stdin=subprocess.PIPE)               # a pipe it holds open until EOF
    if second.returncode != 3 or ADDRESS in second.stdout:                   # not «another runs»
        # Not «another runs»
        raise SmokeFailed(f"a second --shell ended with {second.returncode}, not 3 (or printed an address)")
    stop = run([ade, "--stop"], env)                                         # a flag of the run from source
    if stop.returncode != 1 or "not in the packaged app" not in stop.stderr:  # not refused as packaged
        # Not refused as packaged
        raise SmokeFailed(f"--stop ended with {stop.returncode}: {stop.stderr.strip()[:200]}")
    alone = run([ade], env)                                                  # no argument
    if alone.returncode != 2 or "usage:" not in alone.stderr:                # not the usage line
        # Not the usage line
        raise SmokeFailed(f"`ade` alone ended with {alone.returncode}: {alone.stderr.strip()[:200]}")
    # The three refusals, said
    print("smoke: a second --shell ends with 3; --stop is refused with 1; `ade` alone prints the usage, 2")


def watch_helper(ade: Path, backend: Path, env: dict) -> None:
    """`ade --helper watch` (in `_internal`, the folder `fs_watch._PACKAGE_PARENT` names when frozen) prints its
    ready line, and ends when its input closes."""
    cwd = backend / "_internal"                                              # where FsWatch starts it, frozen
    if not cwd.is_dir():                                                     # `_PACKAGE_PARENT` would not exist
        # The helper working folder is missing when frozen
        raise SmokeFailed(f"{cwd} is not a folder: the helper's working folder is wrong when frozen")
    # The helper started as FsWatch starts it, frozen: in _internal, with its arguments
    helper = subprocess.Popen([str(ade), "--helper", "watch", "--max-dirs", "10", str(WORK / "watched")], env=env,
                              cwd=str(cwd), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    out = Lines(helper.stdout)                                               # its lines
    try:
        first = out.queue.get(timeout=BOUND_S)                               # its first line
    except queue.Empty:                                                      # silent
        first = None                                                         # failed below
    if first is None or json.loads(first).get("ready") is not True:          # no ready line
        helper.kill()                                                        # never left behind
        # No ready line
        raise SmokeFailed(f"--helper watch printed {first!r}, not its ready line")
    helper.stdin.close()                                                     # its input ends
    code = helper.wait(timeout=BOUND_S)                                      # it ends
    if code != 0:                                                            # not a clean end
        # Not a clean end
        raise SmokeFailed(f"--helper watch ended with {code} when its input closed")
    # Said
    print(f"smoke: --helper watch (working folder {cwd}) printed its ready line and ended with 0")


def without_page(backend: Path) -> Path:
    """A copy of the frozen folder in the container's /tmp with `_internal/ade/web` left out."""
    copy = WORK / "without-web" / "backend"                                  # the container's own
    shutil.copytree(backend, copy, symlinks=True, ignore=lambda folder, names: (  # the page's folder only
        ["web"] if Path(folder) == backend / "_internal" / "ade" else []))
    print(f"smoke: --without-web: running on {copy}, its _internal/ade/web left out")  # said
    return copy                                                              # run in its place


def launcher_checks():
    """`smoke_launcher.py` beside this file, loaded by its path: `-I` puts no folder on the search
    path."""
    spec = importlib.util.spec_from_file_location("smoke_launcher", Path(__file__).with_name("smoke_launcher.py"))
    checks = importlib.util.module_from_spec(spec)                           # not run yet
    spec.loader.exec_module(checks)                                          # its steps defined
    return checks                                                            # `present`, `first_on_path`


def inside(without_web: bool) -> None:
    """Every check in order; `SmokeFailed` at the first that is not so."""
    loopback()                                                               # first: a missing loopback in its words
    backend = without_page(BACKEND) if without_web else BACKEND              # the folder run
    listing(BACKEND)                                                         # the bundle's own listing
    env, ade, checks = folders(backend), backend / "ade", launcher_checks()  # the environment; the executable; the launcher's
    first = subprocess.Popen([str(ade), "--shell"], env=env, cwd="/tmp", stdin=subprocess.PIPE,
                             stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)  # the shell's child
    try:
        out = Lines(first.stdout)                                            # its lines
        url = out.next_address("--shell")                                    # the window's load
        fetch(url)                                                           # the page and its files
        first.stdin.write(b"address\n"), first.stdin.flush()                 # a fresh one, asked
        if out.next_address("address") == url:                               # the same code again
            raise SmokeFailed("`address` gave the same address again")       # not fresh
        print("smoke: `address` gave a fresh ADDRESS line")                  # said
        verdict(ade, env)                                                    # the client, the verdict
        checks.present(ade, env, WORK, SmokeFailed)                          # the client's launcher, by its name
        refusals(ade, env)                                                   # the three refusals
        watch_helper(ade, backend, env)                                      # the helper, frozen
        ended(first)                                                         # closing the pipe ends it
        no_layer()                                                           # its start said no optional layer
    finally:
        if first.poll() is None:                                             # still there after a failure
            first.kill()                                                     # never left behind
    library_path()                                                           # the library path the stand-in shell saw
    checks.first_on_path(ade, env, WORK, SmokeFailed)                        # what the backend's `claude` sees


def ended(first: subprocess.Popen) -> None:
    """Closing the first backend's input ends it with 0 and removes its control file."""
    first.stdin.close()                                                      # the window closed
    try:
        code = first.wait(timeout=BOUND_S)                                   # its clean stop
    except subprocess.TimeoutExpired:                                        # still running
        # Still running after its input closed
        raise SmokeFailed(f"the backend did not end within {BOUND_S:.0f} s of its input closing") from None
    if code != 0 or (WORK / "run" / "haides" / "control.json").exists():     # not a clean end
        # Not a clean end, or the control file left
        raise SmokeFailed(f"closing the pipe ended the backend with {code} (control file left: "
                          f"{(WORK / 'run' / 'haides' / 'control.json').exists()})")
    print("smoke: closing the pipe ended the backend with 0, its control file removed")  # said


def no_layer() -> None:
    """The first backend's log says, once, that its start installed no optional layer: `start.layer {state: none}`."""
    log = WORK / "data" / "haides" / "haides.log"                            # the backend's log, in the smoke's folder
    lines = log.read_text(encoding="utf-8").splitlines() if log.exists() else []  # one JSON object a line
    said = [json.loads(line) for line in lines if '"start.layer"' in line]  # the seam's events
    if [{k: v for k, v in e.items() if k != "at"} for e in said] != [{"kind": "start.layer", "state": "none"}]:
        # Not exactly one start.layer with state none
        raise SmokeFailed(f"the backend's log says {said} for the optional layer, not one start.layer none")
    print("smoke: the backend's log says start.layer none, once: no optional layer in the frozen backend")  # said


def library_path() -> None:
    """Every start of the stand-in shell saw a library path that does not name the frozen folder."""
    # The lines the stand-in wrote, one per start
    saw = (WORK / "shell-saw").read_text(encoding="utf-8").splitlines() if (WORK / "shell-saw").exists() else []
    if not saw:                                                              # the backend never ran the shell
        raise SmokeFailed("the stand-in SHELL never ran")                    # the check proves nothing then
    dirty = [line for line in saw if not line.startswith("clean ")]          # the bundle's libraries first
    if dirty:                                                                # the library path not put back
        # The library path not put back
        raise SmokeFailed(f"a program the backend started got the bundle's library path: {dirty[0]}")
    # Said
    print(f"smoke: the stand-in SHELL ran {len(saw)} time(s), each with a clean library path: {saw[0]}")


def main(argv: list[str]) -> int:
    """On the host: the container. Inside (`--inside`): the checks; exit code 1 at the first failure."""
    without_web = "--without-web" in argv                                    # the failure seen on purpose
    if "--inside" not in argv:                                               # on the host
        return host(without_web)                                             # the container's exit code
    try:
        inside(without_web)                                                  # every check
    except SmokeFailed as failure:                                           # the first that is not so
        print(f"smoke: FAILED: {failure}", flush=True)                       # said
        return 1                                                             # not passed
    print("smoke: passed", flush=True)                                       # all of it
    return 0                                                                 # passed


if __name__ == "__main__":                                                   # host or inside
    sys.exit(main(sys.argv[1:]))                                             # its exit code
