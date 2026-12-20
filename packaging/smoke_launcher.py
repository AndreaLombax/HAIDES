"""The client's launcher in the frozen backend: the steps `packaging/smoke_backend.py` runs inside
its container. That file loads this one by its path (`-I` puts no folder on the search path) and gives each step the
smoke's own failure class, so that a step that is not so ends the smoke as every other check does.

While the first backend runs (`present`, after the verdict and before that backend is ended):
- the launcher `<XDG_DATA_HOME>/haides/bin/haides` is there with mode 0755, its folder with 0700, and it runs the frozen
  executable;
- run by its NAME, as a session runs it (`haides state` with the launcher's folder first on a PATH of its own), it ends
  with 0 and answers `ok` with a `result` object (never `sh <launcher>`: that would pass with a wrong mode, with no
  `#!` line, or on a folder mounted noexec);
- a copy whose program does not exist, run with `sh`: the one line `GONE_LINE` of `ade/adapters/client_launcher.py`
  on standard error, its code `GONE_CODE`, nothing on standard output.
After every other check (`first_on_path`): a third `--shell` start with a stand-in `claude` first on its PATH, which
appends the PATH it was given to a file and exits 1: the first entry of each PATH it recorded is the launcher's
folder. The stand-in SHELL runs before the merge and can never see that folder; `claude` is the program that gets the
environment of the sessions (the backend runs `claude --version` and the list at its start).
"""
from __future__ import annotations

import ast                                                                   # the launcher's constants, read not imported
import json                                                                  # `ade state`'s answer
import shlex                                                                 # the program as the launcher quotes it
import stat                                                                  # the modes
import subprocess                                                            # the launcher run; the third start
import time                                                                  # the bounds
from pathlib import Path                                                     # the files

SOURCE = Path(__file__).resolve().parents[1] / "ade" / "adapters" / "client_launcher.py"  # at /src, never imported
BOUND_S = 30.0                                                               # every wait, at most
FILE_MODE, FOLDER_MODE = 0o755, 0o700                                        # the launcher's; its folder's
# The stand-in `claude` of the third start: it records the PATH it was given, and fails
STAND_IN_CLAUDE = """#!/bin/sh
# The smoke's stand-in for `claude` (task adfa2c, A7): it appends the PATH it was given to a file, and fails.
printf '%s\\n' "$PATH" >> {saw}
exit 1
"""


def launcher_of(env: dict) -> Path:
    """Where the backend over `env` writes the client's launcher: `<XDG_DATA_HOME>/haides/bin/haides`."""
    return Path(env["XDG_DATA_HOME"]) / "haides" / "bin" / "haides"           # the data folder's `bin`


def constant(name: str, failed: type):
    """The literal value of `name` at the top of `ade/adapters/client_launcher.py`, read from its source; `failed`
    when it is not there."""
    for node in ast.parse(SOURCE.read_text(encoding="utf-8")).body:          # its statements
        if isinstance(node, ast.Assign) and any(getattr(t, "id", "") == name for t in node.targets):  # `NAME = …`
            return ast.literal_eval(node.value)                              # its literal
    raise failed(f"{name} not found in {SOURCE}")                            # the contract moved


def run(argv: list, env: dict, failed: type) -> subprocess.CompletedProcess:
    """`argv` with `env` alone, bounded; its result; `failed` when it cannot start or outlives the bound."""
    try:
        return subprocess.run([str(a) for a in argv], env=env, cwd="/tmp", stdin=subprocess.DEVNULL,
                              capture_output=True, text=True, timeout=BOUND_S, check=False)  # whole
    except subprocess.TimeoutExpired:                                        # it hung
        raise failed(f"{' '.join(str(a) for a in argv)} did not end within {BOUND_S:.0f} s") from None
    except OSError as error:                                                 # not found, not runnable
        raise failed(f"{' '.join(str(a) for a in argv)} could not start: {error}") from None


def present(ade: Path, env: dict, work: Path, failed: type) -> None:
    """The launcher there with its modes and its program, run by its name, and its copy whose program is gone."""
    launcher = launcher_of(env)                                              # `/tmp/smoke/data/haides/bin/haides`
    if not launcher.is_file():                                               # never written
        raise failed(f"no client launcher at {launcher}")                    # said
    modes = stat.S_IMODE(launcher.stat().st_mode), stat.S_IMODE(launcher.parent.stat().st_mode)  # file, folder
    if modes != (FILE_MODE, FOLDER_MODE):                                    # another mode
        raise failed(f"the launcher's mode is {modes[0]:o} and its folder's {modes[1]:o}, not 755 and 700")
    text = launcher.read_text(encoding="utf-8")                              # the script
    if not text.startswith("#!/bin/sh\n") or f"exec {shlex.quote(str(ade))} \"$@\"\n" not in text:  # its program
        raise failed(f"the launcher does not run {ade}: {text!r}")           # said, whole
    print(f"smoke: the client launcher {launcher} is there, mode {modes[0]:o}, its folder {modes[1]:o}; it runs {ade}")
    by_name(launcher, env, failed)                                           # as a session runs it
    gone(launcher, ade, env, work, failed)                                   # its program gone


def by_name(launcher: Path, env: dict, failed: type) -> None:
    """`haides state` found by its name on a PATH with the launcher's folder first: 0 and `{ok: true, result: {…}}`."""
    path = f"{launcher.parent}:/usr/bin:/bin"                                # the launcher's folder first
    done = run(["haides", "state"], {**env, "PATH": path}, failed)           # found by the program search
    try:
        answer = json.loads(done.stdout) if done.returncode == 0 else None   # `{ok, result}`
    except json.JSONDecodeError:                                             # not the client's answer
        answer = None                                                        # failed below
    if not isinstance(answer, dict) or answer.get("ok") is not True or not isinstance(answer.get("result"), dict):
        # Not the client's answer: its code and its streams, cut
        raise failed(f"`haides state` by its name ended with {done.returncode}: {done.stdout[:200]!r} "
                     f"{done.stderr.strip()[:200]!r}")
    print(f"smoke: `haides state` run by its name (PATH {path}) ends with 0 and answers ok with a result")  # said


def gone(launcher: Path, ade: Path, env: dict, work: Path, failed: type) -> None:
    """A copy of the launcher whose program does not exist, run with `sh`: the one line, its code, no output."""
    copy, missing = work / "launcher-gone", work / "gone" / "haides"         # the copy; a program never made
    # The same script, its program replaced by one that does not exist
    copy.write_text(launcher.read_text(encoding="utf-8").replace(shlex.quote(str(ade)), shlex.quote(str(missing))),
                    encoding="utf-8")
    done = run(["/bin/sh", copy], env, failed)                               # the copy alone is run with sh
    line, code = constant("GONE_LINE", failed), constant("GONE_CODE", failed)  # what it must say, and its code
    if (done.returncode, done.stdout, done.stderr) != (code, "", line + "\n"):  # anything else
        raise failed(f"the launcher with its program gone ended with {done.returncode}: stdout "
                     f"{done.stdout[:200]!r}, stderr {done.stderr[:200]!r}")  # said
    print(f"smoke: a copy whose program is gone, run with sh: the one line on standard error, code {code}, "
          "nothing on standard output")                                      # said


def first_on_path(ade: Path, env: dict, work: Path, failed: type) -> None:
    """A third `--shell` start with a stand-in `claude` first on its PATH: every PATH it recorded begins with the
    launcher's folder, and closing the pipe ends that backend with 0."""
    programs, saw = work / "claude-bin", work / "claude-saw"                 # the stand-in's folder; its record
    programs.mkdir(exist_ok=True)                                            # in the container's /tmp
    (programs / "claude").write_text(STAND_IN_CLAUDE.format(saw=saw), encoding="utf-8")  # the only `claude`
    (programs / "claude").chmod(FILE_MODE)                                   # run by its name
    third_env = {**env, "PATH": f"{programs}:{env['PATH']}"}                 # the stand-in first, then the system's
    third = subprocess.Popen([str(ade), "--shell"], env=third_env, cwd="/tmp", stdin=subprocess.PIPE,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)  # the shell's child
    try:
        end = time.monotonic() + BOUND_S                                     # bounded
        while time.monotonic() < end and not saw.exists():                   # until `claude` ran once
            time.sleep(0.1)                                                  # the backend's own pace
        third.stdin.close()                                                  # the window closed
        code = third.wait(timeout=BOUND_S)                                   # its clean stop
    except subprocess.TimeoutExpired:                                        # still running
        raise failed(f"the third --shell did not end within {BOUND_S:.0f} s of its input closing") from None
    finally:
        if third.poll() is None:                                             # still there after a failure
            third.kill(), third.wait()                                       # never left behind
    recorded = saw.read_text(encoding="utf-8").splitlines() if saw.exists() else []  # one PATH per run
    folder = str(launcher_of(env).parent)                                    # what must come first
    if not recorded or any(line.split(":")[0] != folder for line in recorded) or code != 0:  # not so
        raise failed(f"the third --shell (exit code {code}): the stand-in claude recorded {recorded[:3]}, "
                     f"not {folder} first")                                  # said
    print(f"smoke: a third --shell: the stand-in claude ran {len(recorded)} time(s), each with {folder} first on "
          "its PATH; closing the pipe ended it with 0")                      # said
