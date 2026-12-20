"""One package's smoke: run by `packaging/smoke_packages.py`, inside a throwaway container of
that package's system (as its non-root user, `--network none`), or on the host for the one extracted AppImage; never
by hand. `python3 -I smoke_app.py --start <program> --resources <folder> [--appdir <folder> --appimage <file>]
[--host]`, with an interpreter that has aiohttp (the build image's copy, or the worktree's own on the host).

The app is started with an emptied environment: its own HOME and XDG folders under /tmp/smoke (or `--work`), a PATH
with no `claude`, a stand-in SHELL, no display variable; with Chromium's own switches ON THIS COMMAND LINE:
`--ozone-platform=headless --disable-gpu --remote-debugging-port=<port>`. Never `--no-sandbox` to get a window.
- The window: through the debugging port, the page's `document.documentElement.dataset.state` becomes `ready`; the
  renderer runs in a user namespace of its own (the sandbox on), and the browser's command line has no `--no-sandbox`
  (the AppImage's launcher adds it by itself when `unshare -Ur true` fails); then `<resources>/backend/ade state`
  answers, polled, `rows_problem.kind == "claude"` and `terminal.card.kind == "claude-absent"`; then the window is
  closed through the debugging port (`Target.closeTarget`, as a person closes it): exit code 0, and every pid
  recorded while the app ran (Electron's, the backend's, their children) is gone.
- The stand-in SHELL saw no library path, PATH, XDG_DATA_DIRS or GSETTINGS_SCHEMA_DIR naming the frozen folder or
  the AppImage's folder.
- The refusal: the executable started with `--no-sandbox` on this command line says the shell's
  words on standard error, starts no backend, shows its message (closed through the port) and ends with code 1.
- The client without a display, recorded and never gating: `<program> state` with no display variable, then with
  an Xvfb display of this container (never the host's), bounded, and what it did.
A refusal of the sandbox at the start is recorded with its own line and the user id, and ends the smoke (no window
in a container on that system). Exit code 1 at the first check that is not so, with one line saying what.
"""
from __future__ import annotations

import argparse                                                              # the command line
import asyncio                                                               # the debugging port's socket
import importlib.util                                                        # proc_tree.py, by its path
import json                                                                  # the port's answers, `ade state`'s
import os                                                                    # /proc, modes, the user id
import shutil                                                                # which programs exist
import socket                                                                # a free port, the loopback
import subprocess                                                            # the app, the client
import sys                                                                   # the exit code
import time                                                                  # the bounds
import urllib.request                                                        # the port's HTTP answers
from pathlib import Path                                                     # the tree

import aiohttp                                                               # the port's WebSocket (the image's copy)

BOUND_S, READY_S = 30.0, 90.0                                                # a wait; the page's first ready
NO_PROXY = urllib.request.build_opener(urllib.request.ProxyHandler({}))      # the loopback never through a proxy
REFUSAL = "cannot keep the browser's sandbox on this system"                 # shell/words.js noSandbox, written out
VARIABLES = ("LD_LIBRARY_PATH", "PATH", "XDG_DATA_DIRS", "GSETTINGS_SCHEMA_DIR")  # what the stand-in reports
STAND_IN = """#!/bin/sh
# The smoke's stand-in for the person's shell: it prints no environment block; it writes what it was given.
{{ echo start; for n in LD_LIBRARY_PATH PATH XDG_DATA_DIRS GSETTINGS_SCHEMA_DIR; do
  eval "v=\\${{$n-<unset>}}"; echo "$n=$v"; done; }} >> {saw}
exit 0
"""


class SmokeFailed(AssertionError):
    """The first thing that is not so: its message says what."""


def said(text: str) -> None:
    """One line of the smoke's report."""
    print(f"smoke-app: {text}", flush=True)                                  # flushed: read as it comes


def free_port() -> int:
    """A port of the loopback nobody holds now."""
    with socket.socket() as probe:                                           # a TCP socket
        probe.bind(("127.0.0.1", 0))                                         # any port
        return probe.getsockname()[1]                                        # its number


def _proc_tree():
    """`packaging/proc_tree.py`, loaded from its file beside this one (packaging/ is no package)."""
    spec = importlib.util.spec_from_file_location("proc_tree", Path(__file__).resolve().parent / "proc_tree.py")
    loaded = importlib.util.module_from_spec(spec)                           # not run yet
    spec.loader.exec_module(loaded)                                          # its names defined
    return loaded                                                            # Tree, stat_of, command_of


_TREE = _proc_tree()                                                         # loaded once
Tree, stat_of, command_of = _TREE.Tree, _TREE.stat_of, _TREE.command_of      # as if defined here


def folders(work: Path, args) -> dict[str, str]:
    """The app's emptied environment: its own folders under `work`, no claude on the PATH, the stand-in SHELL; in
    the AppImage, APPDIR and APPIMAGE as its runtime exports them when it mounts itself."""
    values = {name: work / sub for name, sub in (("HOME", "home"), ("XDG_CONFIG_HOME", "config"),
              ("XDG_DATA_HOME", "data"), ("XDG_CACHE_HOME", "cache"), ("XDG_RUNTIME_DIR", "run"))}
    for path in values.values():                                             # each made
        path.mkdir(parents=True, exist_ok=True)                              # the run's own
    os.chmod(values["XDG_RUNTIME_DIR"], 0o700)                               # a runtime folder's mode
    shell = work / "shell"                                                   # the stand-in
    shell.write_text(STAND_IN.format(saw=work / "shell-saw"), encoding="utf-8")  # it writes what it saw
    shell.chmod(0o755)                                                       # run by its absolute path
    env = {"PATH": "/usr/bin:/bin", "SHELL": str(shell), **{k: str(v) for k, v in values.items()}}
    if args.appdir:                                                          # the extracted AppImage
        env.update(APPDIR=str(args.appdir), APPIMAGE=str(args.appimage))     # as the type-2 runtime exports them
    if shutil.which("claude", path=env["PATH"]):                             # a claude would be found
        raise SmokeFailed("a claude is on the app's PATH")                   # never
    return env                                                               # explicit, nothing inherited


def get_json(port: int, path: str):
    """One answer of the debugging port's HTTP side, as JSON; None while it does not answer."""
    try:
        with NO_PROXY.open(f"http://127.0.0.1:{port}{path}", timeout=2) as answer:  # loopback, never a proxy
            return json.loads(answer.read())                                 # its JSON
    except (OSError, ValueError):                                            # not listening yet, or gone
        return None                                                          # asked again


def cdp(url: str, method: str, params: dict) -> dict:
    """One call of Chromium's protocol over the target's WebSocket, within the bound; its answer."""
    return asyncio.run(asyncio.wait_for(_cdp(url, method, params), BOUND_S))  # never a hang


async def _cdp(url: str, method: str, params: dict) -> dict:
    """`cdp`'s call itself."""
    async with aiohttp.ClientSession() as session:                           # no Origin header, no proxy read
        async with session.ws_connect(url, max_msg_size=0) as ws:            # the target's socket
            await ws.send_json({"id": 1, "method": method, "params": params})  # the call
            async for message in ws:                                         # until its answer
                data = json.loads(message.data)                              # one frame
                if data.get("id") == 1:                                      # the answer, not an event
                    return data                                              # read by the caller
    raise SmokeFailed(f"no answer to {method}")                              # the socket closed first


def targets(port: int, prefix: str, app: subprocess.Popen, bound: float) -> dict:
    """The first page target whose address starts with `prefix`, within `bound`; `SmokeFailed` otherwise."""
    end = time.monotonic() + bound                                           # bounded
    while time.monotonic() < end and app.poll() is None:                     # the app still runs
        found = [t for t in get_json(port, "/json/list") or [] if t.get("type") == "page"
                 and t.get("url", "").startswith(prefix)]                    # the page asked for
        if found:                                                            # there
            return found[0]                                                  # its target
        time.sleep(0.3)                                                      # asked again
    raise SmokeFailed(f"no page {prefix}… within {bound:.0f} s (app exit code {app.poll()})")


def ready(port: int, app: subprocess.Popen) -> dict:
    """The backend's page, once `document.documentElement.dataset.state` is `ready`; its target."""
    page = targets(port, "http://127.0.0.1:", app, READY_S)                  # the backend's page
    end, state = time.monotonic() + READY_S, None                            # bounded; the last state read
    while time.monotonic() < end:                                            # not yet past it
        answer = cdp(page["webSocketDebuggerUrl"], "Runtime.evaluate", {
            "expression": "document.documentElement.dataset.state", "returnByValue": True})  # read in the page
        state = answer.get("result", {}).get("result", {}).get("value")      # its value
        if state == "ready":                                                 # drawn
            said("the window's page reached dataset.state == ready")         # said
            return page                                                      # for the close
        time.sleep(0.5)                                                      # read again
    raise SmokeFailed(f"the page did not reach ready within {READY_S:.0f} s (last: {state!r})")


def close(port: int, target: dict) -> None:
    """Close a window through the browser's own socket, as a person closes it (`Target.closeTarget`)."""
    browser = (get_json(port, "/json/version") or {}).get("webSocketDebuggerUrl")  # the browser's socket
    if not browser:                                                          # the port went away
        raise SmokeFailed("the debugging port stopped answering before the window was closed")
    cdp(browser, "Target.closeTarget", {"targetId": target["id"]})          # the window closed


def sandbox(tree: Tree, app: subprocess.Popen) -> None:
    """The browser runs without `--no-sandbox`; a renderer runs in a user namespace of its own."""
    browser = command_of(str(app.pid))                                       # Electron's own command line
    if "--no-sandbox" in browser.split():                                    # the AppImage's launcher added it
        raise SmokeFailed("the app was started with --no-sandbox (by its launcher, not by this smoke)")
    own = os.readlink(f"/proc/{app.pid}/ns/user")                           # the browser's user namespace
    renderers = [p for p, words in tree.commands.items() if "--type=renderer" in words and stat_of(p)]  # alive ones
    namespaced = [p for p in renderers if os.readlink(f"/proc/{p}/ns/user") != own]  # a namespace of their own
    if not namespaced:                                                       # no renderer of its own namespace
        raise SmokeFailed(f"no renderer in a user namespace of its own ({len(renderers)} renderers)")
    said(f"the sandbox is on: no --no-sandbox; {len(namespaced)} of {len(renderers)} renderers in their own user "
         "namespace")                                                        # said


def verdict(resources: Path, env: dict) -> None:
    """`<resources>/backend/ade state` answers; polled until Claude Code is said absent."""
    end, seen = time.monotonic() + BOUND_S, None                             # bounded; the last answer
    while time.monotonic() < end:                                            # not yet past it
        done = subprocess.run([str(resources / "backend" / "ade"), "state"], env=env, capture_output=True,
                              text=True, timeout=BOUND_S, check=False)       # the frozen backend as the client
        if done.returncode != 0:                                             # refused or no backend
            raise SmokeFailed(f"`backend/ade state` ended with {done.returncode}: {done.stderr.strip()[:200]}")
        result = json.loads(done.stdout).get("result") or {}                 # the pushed state
        seen = ((result.get("rows_problem") or {}).get("kind"),
                ((result.get("terminal") or {}).get("card") or {}).get("kind"))  # the two verdict fields
        if seen == ("claude", "claude-absent"):                              # both say it
            said("backend/ade state: rows_problem.kind=claude, terminal.card.kind=claude-absent")
            return                                                           # done
        time.sleep(0.5)                                                      # read again
    raise SmokeFailed(f"Claude Code was not said absent within {BOUND_S:.0f} s (last: {seen})")


def started(argv: list[str], env: dict, work: Path, name: str) -> "tuple[subprocess.Popen, Tree]":
    """`argv` with `env` alone, its two streams to files of `work`; its process and its tree, being read."""
    out, err = open(work / f"{name}.out", "wb"), open(work / f"{name}.err", "wb")  # kept for the report
    app = subprocess.Popen(argv, env=env, cwd=str(work), stdin=subprocess.DEVNULL, stdout=out, stderr=err)
    out.close(), err.close()                                                 # the child holds them
    return app, Tree(app.pid)                                                # read while it runs


def ended(app: subprocess.Popen, tree: Tree, what: str, code: int) -> None:
    """`app` ends with `code` within the bound, and nothing it started is left."""
    try:
        got = app.wait(timeout=BOUND_S)                                      # its end
    except subprocess.TimeoutExpired:                                        # still there
        app.kill()                                                           # never left behind
        raise SmokeFailed(f"{what}: the app did not end within {BOUND_S:.0f} s") from None
    time.sleep(1.0)                                                          # the children reaped
    tree.stop()                                                              # reading ends
    left = tree.alive()                                                      # the same processes, still running
    if got != code or left:                                                  # another code, or something left
        raise SmokeFailed(f"{what}: exit code {got} (wanted {code}); still running: {[tree.commands[p] for p in left]}")
    said(f"{what}: exit code {got}; all {len(tree.seen)} recorded pids are gone")  # said


def refused_at_start(app: subprocess.Popen, work: Path, name: str) -> None:
    """When the app ended before its page with Chromium's sandbox refusal: that line and the user id, recorded."""
    if app.poll() is None:                                                   # it runs: not this case
        return                                                               # nothing to record
    lines = (work / f"{name}.err").read_text(errors="replace").splitlines()  # its standard error
    refusal = [line for line in lines if "sandbox" in line.lower()][:2]      # Chromium's own words, if any
    if not refusal:                                                          # another early end
        raise SmokeFailed(f"the app ended with {app.poll()} before its page: {lines[-2:]}")  # its last words
    raise SmokeFailed(f"the sandbox was refused at the start, uid {os.getuid()}: {refusal} "
                      "(no window in a container on this system)")


def main_run(args, env: dict, work: Path) -> None:
    """The window: ready, sandboxed, the verdict, closed; then what the stand-in shell saw."""
    port = free_port()                                                       # the debugging port
    switches = ["--ozone-platform=headless", "--disable-gpu", f"--remote-debugging-port={port}"]  # Chromium's own
    app, tree = started([str(args.start), *switches], env, work, "main")     # the app
    try:
        try:
            page = ready(port, app)                                          # the page ready
        except SmokeFailed:                                                  # maybe a refused sandbox
            refused_at_start(app, work, "main")                              # said in its own words
            raise                                                            # else as it was
        sandbox(tree, app)                                                   # the sandbox on
        if not tree.backends():                                              # the shell's child
            raise SmokeFailed("no backend/ade --shell among the app's processes")
        verdict(args.resources, env)                                         # the client, the verdict
        close(port, page)                                                    # the window closed
        ended(app, tree, "closing the window", 0)                            # both processes gone
    finally:
        if app.poll() is None:                                               # after a failure
            app.kill()                                                       # never left behind
    stand_in(work, args)                                                     # the paths the stand-in shell saw


def stand_in(work: Path, args) -> None:
    """Every start of the stand-in shell saw none of the four variables name the frozen folder or the AppImage's."""
    lines = (work / "shell-saw").read_text().splitlines() if (work / "shell-saw").exists() else []
    if "start" not in lines:                                                 # the backend never ran it
        raise SmokeFailed("the stand-in SHELL never ran")                    # nothing proven then
    banned = [str(args.resources / "backend")] + ([str(args.appdir)] if args.appdir else [])  # folders not to name
    dirty = [line for line in lines if line != "start" and any(b in line for b in banned)]  # one names one
    if dirty:                                                                # the environment leaked
        raise SmokeFailed(f"the stand-in SHELL was given: {dirty[0]}")       # said
    said(f"the stand-in SHELL ran {lines.count('start')} time(s); none of {', '.join(VARIABLES)} named "
         f"{' or '.join(banned)}: {[line for line in lines if line != 'start']}")  # what it saw


def refusal_run(args, env: dict, work: Path) -> None:
    """The executable with `--no-sandbox` on this command line: the words, no backend, its message, code 1."""
    port = free_port()                                                       # the debugging port
    argv = [str(args.executable), "--no-sandbox", "--ozone-platform=headless", "--disable-gpu",
            f"--remote-debugging-port={port}"]                               # the switch, given here alone
    app, tree = started(argv, env, work, "refusal")                          # the app
    try:
        message = targets(port, "data:", app, READY_S)                       # the message's own page
        time.sleep(1.0)                                                      # its tree read a few times
        if tree.backends():                                                  # a backend started anyway
            raise SmokeFailed("--no-sandbox: a backend was started")         # never
        close(port, message)                                                 # closed as a person would
        ended(app, tree, "--no-sandbox refused", 1)                          # code 1, nothing left
    finally:
        if app.poll() is None:                                               # after a failure
            app.kill()                                                       # never left behind
    words = (work / "refusal.err").read_text(errors="replace")               # its standard error
    if REFUSAL not in words:                                                 # not the shell's words
        raise SmokeFailed("--no-sandbox: the shell's words are not on standard error")
    said(f"--no-sandbox: the words on standard error, no backend among {len(tree.seen)} pids, exit code 1")


def state_run(args, env: dict, work: Path, label: str) -> None:
    """Recorded only: `<start> state` bounded at 15 s; its code or that it ran on, whether a backend started."""
    app, tree = started([str(args.start), "state"], env, work, f"q027-{label}")  # no switch of the smoke
    try:
        code = app.wait(timeout=15)                                          # it ended by itself
    except subprocess.TimeoutExpired:                                        # it ran on: a plain start
        code = None                                                          # said below
    backends = len(tree.backends())                                          # did it start the backend
    if app.poll() is None:                                                   # still running
        app.terminate()                                                      # a terminate signal
        try:
            app.wait(timeout=BOUND_S)                                        # its end
        except subprocess.TimeoutExpired:                                    # deaf to it
            app.kill()                                                       # ended
    time.sleep(1.0)                                                          # reaped
    tree.stop()                                                              # reading ends
    err = (work / f"q027-{label}.err").read_text(errors="replace").strip().splitlines()  # what it said
    said(f"Q-027 {label}: `{Path(args.start).name} state` → "
         + (f"ended by itself with {code}" if code is not None else "still running at 15 s, then terminated")
         + f"; backend started: {'yes' if backends else 'no'}; left running: {len(tree.alive())}; "
         + f"stderr's last line: {(err or ['(none)'])[-1][:160]!r}")         # recorded, never gating


def q027(args, env: dict, work: Path) -> None:
    """The client's `state` with no display variable, then with an Xvfb display of this container."""
    state_run(args, env, work, "no-display")                                 # no display at all
    if not shutil.which("Xvfb"):                                             # none in this image
        said("Q-027 xvfb: no Xvfb here: not recorded")                       # said
        return                                                               # nothing more
    xvfb = subprocess.Popen(["Xvfb", ":99", "-screen", "0", "1280x800x24", "-nolisten", "tcp"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)  # this container's display
    try:
        time.sleep(2.0)                                                      # listening
        state_run(args, {**env, "DISPLAY": ":99"}, work, "xvfb")             # with that display
    finally:
        xvfb.terminate(), xvfb.wait(timeout=BOUND_S)                         # ended


def install_facts(args) -> None:
    """Recorded: the installed chrome-sandbox's mode, an AppArmor profile shipped or not, user namespaces here."""
    root = args.resources.parent                                             # the install's folder
    mode = oct(os.stat(root / "chrome-sandbox").st_mode & 0o7777) if (root / "chrome-sandbox").exists() else "none"
    profiles = sorted(str(p) for p in Path("/etc/apparmor.d").glob("*") if p.is_file() and root.name.lower()
                      in p.name.lower()) if Path("/etc/apparmor.d").is_dir() else []  # a profile of the app
    userns = subprocess.run(["unshare", "--user", "true"], capture_output=True, check=False).returncode == 0
    said(f"uid {os.getuid()}; {root}/chrome-sandbox mode {mode}; AppArmor profile: {profiles or 'none'}; "
         f"`unshare --user true` as this user: {'works' if userns else 'refused'}")  # recorded


def extract(appimage: Path, where: Path) -> None:
    """The AppImage extracted by its own runtime into `where/squashfs-root` (`--appimage-extract`: no FUSE needed)."""
    where.mkdir(parents=True, exist_ok=True)                                 # the run's own folder
    done = subprocess.run([str(appimage), "--appimage-extract"], cwd=str(where), capture_output=True, check=False)
    if done.returncode != 0:                                                 # it could not
        raise SmokeFailed(f"--appimage-extract ended with {done.returncode}")  # said
    runtime = subprocess.run([str(appimage), "--appimage-version"], capture_output=True, text=True, check=False)
    said(f"extracted {appimage.name} with its runtime ({(runtime.stdout + runtime.stderr).strip()}) "
         "into squashfs-root: this proves its contents, not its start on a clean machine")  # said


def main(argv: list[str]) -> int:
    """Every check in order; exit code 1 at the first that is not so."""
    parser = argparse.ArgumentParser(prog="smoke_app.py")                    # the command line
    for name in ("--start", "--executable", "--resources", "--work"):       # the paths
        parser.add_argument(name, type=Path)                                 # each a path
    parser.add_argument("--appdir", type=Path), parser.add_argument("--appimage", type=Path)  # the AppImage's
    parser.add_argument("--host", action="store_true")                       # the one run on the host
    args = parser.parse_args(argv)                                           # read
    work = args.work or Path("/tmp/smoke")                                   # the run's own folder
    try:
        if args.appimage and not args.appdir.exists():                       # the AppImage, not extracted yet
            extract(args.appimage, args.appdir.parent)                       # as its own runtime extracts
        install_facts(args)                                                  # recorded
        env = folders(work, args)                                            # the emptied environment
        main_run(args, env, work)                                            # the window
        if not args.host:                                                    # in a container only
            refusal_run(args, env, work)                                     # `--no-sandbox` refused
            q027(args, env, work)                                            # recorded
    except SmokeFailed as failure:                                           # the first that is not so
        said(f"FAILED: {failure}")                                           # said
        return 1                                                             # not passed
    said("passed")                                                           # all of it
    return 0                                                                 # passed


if __name__ == "__main__":                                                   # in a container, or on the host
    sys.exit(main(sys.argv[1:]))                                             # its exit code
