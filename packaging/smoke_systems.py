"""The day-0 rehearsal's systems, on the host: `python packaging/smoke_systems.py <step> [<system>…]
--evidence <folder> [--claude <program>]`, steps `build`, `states`, `direct`, `install`, `table`. Systems `deb-jammy`,
`deb-noble`, `rpm-fedora`, `appimage-fedora`, `appimage-noble`, `appimage-jammy`; never `host` (the packaged app binds
a fixed loopback port, and the person's own HAIDES runs on this host).

- `build`: one image a system, `localhost/ade-build:day0-<system>`. The two Ubuntu AppImage systems are new: their
  base by digest (`smoke_packages.UBUNTU`), apt from the dated snapshot through the pinned CA root (as the deb branch
  of `smoke_packages.containerfile`), the libraries the deb depends on under each release's own names, Xvfb, curl and
  the AppImage in /opt/smoke; plus `day0-<system>-fuse`, the same with the release's libfuse 2 (`libfuse2`, or
  `libfuse2t64` on 24.04). These are the only builds that reach the network. The four systems of `smoke_packages` are
  built with `--network=none` FROM their `smoke-<system>` images, where an earlier round installed the package with
  all its dependencies: the old package purged, this build's installed from its file (`apt-get install ./…` or `dnf
  install ./…` with every repository off), or this build's AppImage copied over the old one.
- `states`: in each system, S1 (no claude: `smoke_app.py`, the existing checks, then `smoke_state.py` for the words
  and the picture), S2 (`--claude`, the Claude Code program, bind-mounted read-only at /opt/claude/claude, signed
  out: an empty HOME and CLAUDE_CONFIG_DIR) and S3 (the too-old stand-in, `TOO_OLD`, written under packaging/out).
- `direct` (the two Ubuntu AppImage systems): the file started as a person starts it, without and with libfuse 2,
  without and with `--device /dev/fuse` (given only when podman gives it with no capability added), and once with
  `--appimage-extract-and-run`.
- `install`: the install prompt of the README followed with plain commands in an `appimage-noble` container, from a
  «release» served on its own loopback (`…/releases/latest/download/`), then the S1 checks on the installed file.
- `table`: the results so far, as a Markdown table.
Every run is a `podman run --rm --init --network=none` as the image's user `smoke`, the worktree and packaging/out
read-only, `--evidence` writable at /evidence (its pictures); its output goes to `<evidence>/<label>.log`, one line a
run to `<evidence>/results.jsonl`. Exit code: the number of runs that failed. Run `smoke_backend.py` first: it makes
the interpreter's copy every run uses.
"""
from __future__ import annotations

import argparse                                                              # the command line
import importlib.util                                                        # smoke_packages.py, by its path
import json                                                                  # the results' lines
import os                                                                    # hard links, modes
import shutil                                                                # the release folder's copy
import subprocess                                                            # podman
import sys                                                                   # the exit code
from pathlib import Path                                                     # the tree


def _load(name: str, path: Path):
    """A module loaded from its file (packaging/ is no package)."""
    spec = importlib.util.spec_from_file_location(name, path)                # by its path
    loaded = importlib.util.module_from_spec(spec)                           # not run yet
    spec.loader.exec_module(loaded)                                          # its names defined
    return loaded                                                            # the module


HERE = Path(__file__).resolve().parent                                       # packaging/
PKG = _load("smoke_packages", HERE / "smoke_packages.py")                    # its tables and helpers, unchanged
REPO, OUT = PKG.REPO, PKG.OUT                                                # the worktree; packaging/out
DAY0 = OUT / "day0"                                                          # this rehearsal's files, ignored by git
SYSTEMS = ("deb-jammy", "deb-noble", "rpm-fedora", "appimage-fedora", "appimage-noble", "appimage-jammy")
UBUNTU_LIBS = {                                                              # the deb's Depends, each release's names
    "jammy": "libgtk-3-0 libnotify4 libnss3 libxss1 libxtst6 xdg-utils libatspi2.0-0 libuuid1 libsecret-1-0 libgbm1 "
             "libasound2",
    "noble": "libgtk-3-0t64 libnotify4 libnss3 libxss1 libxtst6 xdg-utils libatspi2.0-0t64 libuuid1 libsecret-1-0 "
             "libgbm1 libasound2t64"}
FUSE = {"jammy": "libfuse2", "noble": "libfuse2t64"}                         # libfuse 2, each release's name
STATE = "/src/packaging/smoke_state.py"                                      # inside a container
TOO_OLD = """#!/bin/sh
# The too-old stand-in: a Claude Code older than the app's FLOOR, signed out, with no session.
case "$1 $2" in
  "--version "*) echo "2.1.316 (Claude Code)"; exit 0 ;;
  "agents "*) echo "[]"; exit 0 ;;
  "auth status") echo '{"loggedIn": false, "authMethod": "none", "apiProvider": "firstParty"}'; exit 1 ;;
esac
echo "stand-in: no answer for: $*" >&2
exit 2
"""                                                                          # --version, agents --json --all, auth status


def image(system: str, fuse: bool = False) -> str:
    """The tag of a system's image (`-fuse`: with libfuse 2)."""
    return f"localhost/ade-build:day0-{system}{'-fuse' if fuse else ''}"     # what this rehearsal builds


def apt_line(packages: str) -> str:
    """apt from the dated snapshot through the pinned root, as `smoke_packages.containerfile`'s deb branch."""
    return (f"DEBIAN_FRONTEND=noninteractive apt-get -q {PKG.CA} install -y {packages}")  # the same options


def ubuntu_appimage(base: str, name: str) -> str:
    """The new Ubuntu AppImage recipe: stock base, the snapshot, the deb's libraries, Xvfb, curl, a user, the file."""
    sources = (f"RUN chmod 644 /etc/apt/isrg-root-x1.pem && (mv /etc/apt/sources.list.d/ubuntu.sources /root/ "
               f"2>/dev/null || true) && printf 'deb {PKG.SNAPSHOT} %s main universe\\n' {base} {base}-updates "
               f"{base}-security > /etc/apt/sources.list && apt-get -q {PKG.CA} update && "
               f"{apt_line(UBUNTU_LIBS[base] + ' xvfb curl')}\n")      # the snapshot, as the deb branch
    return (f"FROM {PKG.UBUNTU[base]}\nCOPY isrg-root-x1.pem /etc/apt/isrg-root-x1.pem\n{sources}"
            f"RUN useradd --create-home smoke\nCOPY {name} /opt/smoke/{name}\nRUN chmod 755 /opt/smoke/{name}\n")


def containerfile(system: str, p: dict, fuse: bool) -> str:
    """A system's recipe: new for the Ubuntu AppImage systems (and their `-fuse` twin), else FROM its smoke image."""
    kind, base = system.split("-")                                           # `deb-jammy` → deb, jammy
    name = PKG.artifact(kind, p)                                             # the package's file
    if fuse:                                                                 # the twin with libfuse 2
        return f"FROM {image(system)}\nRUN {apt_line(FUSE[base])}\n"   # from the snapshot (lists kept)
    if kind == "appimage" and base in PKG.UBUNTU:                            # new: Ubuntu running the AppImage
        return ubuntu_appimage(base, name)                                   # its own recipe
    head = f"FROM localhost/ade-build:smoke-{system}\nCOPY {name} /opt/smoke/{name}\n"  # the earlier image, the file
    if kind == "deb":                                                        # purged, then installed from the file
        return head + f"RUN dpkg --purge {p['slug']} && DEBIAN_FRONTEND=noninteractive apt-get -q install -y " \
                      f"/opt/smoke/{name}\n"                                 # dependencies already there
    if kind == "rpm":                                                        # erased, then installed from the file
        return head + f"RUN rpm -e {p['slug']} && dnf install -y -q --disablerepo='*' /opt/smoke/{name}\n"  # by dnf:
        # rpm 6.1 (Fedora 45) refuses `rpm -i` of the unsigned package; dnf, as a person installs a file, takes it
    return head + f"RUN chmod 755 /opt/smoke/{name}\n"                       # the AppImage over the old one


def build(system: str, p: dict, fuse: bool = False) -> int:
    """`image(system, fuse)` from a context under packaging/out/day0/images; the network only for the new ones."""
    context = DAY0 / "images" / (system + ("-fuse" if fuse else ""))         # the build's context
    context.mkdir(parents=True, exist_ok=True)                               # made once
    name = PKG.artifact(system.split("-")[0], p)                             # the package
    (context / name).unlink(missing_ok=True)                                 # an older link
    os.link(OUT / "packages" / name, context / name)                         # this build's, no copy
    (context / "isrg-root-x1.pem").write_bytes(PKG.ca_root())                # the pinned root
    (context / "Containerfile").write_text(containerfile(system, p, fuse), encoding="utf-8")  # the recipe
    networked = system.split("-")[1] in PKG.UBUNTU and system.startswith("appimage")  # the new Ubuntu images only
    line = ["podman", "build", "--http-proxy=false", "--pull=missing", *([] if networked else ["--network=none"]),
            "-t", image(system, fuse), "-f", str(context / "Containerfile"), str(context)]  # tagged day0-…
    print(f"smoke-systems: build {image(system, fuse)} (network: {'yes' if networked else 'none'})", flush=True)
    return subprocess.run(line, check=False).returncode                      # its exit code


def podman(tag: str, evidence: Path, extra: list[str], argv: list[str]) -> list[str]:
    """A run of `tag` as `smoke`: no network, an init, the tree and packaging/out read-only, the evidence writable."""
    return ["podman", "run", "--rm", "--init", "--http-proxy=false", "--network=none", "--security-opt",
            "label=disable", "--user", "smoke", "-v", f"{REPO}:/src:ro", "-v", f"{OUT}:/out:ro",
            "-v", f"{evidence}:/evidence", *extra, tag, *argv]               # no capability added


def run(label: str, line: list[str], evidence: Path, meta: dict) -> int:
    """One container run: its output to `<label>.log`, one line to results.jsonl; its exit code."""
    log = evidence / f"{label}.log"                                          # the evidence file
    with open(log, "w", encoding="utf-8") as out:                            # both streams
        out.write("$ " + " ".join(line) + "\n")                              # the command, first
        out.flush()                                                          # before the child writes
        code = subprocess.run(line, stdout=out, stderr=subprocess.STDOUT, check=False).returncode  # the run
    record = {"label": label, "code": code, "log": log.name, **meta}         # one line
    with open(evidence / "results.jsonl", "a", encoding="utf-8") as results:  # appended
        results.write(json.dumps(record) + "\n")                             # kept
    print(f"smoke-systems: {label}: exit code {code}", flush=True)           # said
    return code                                                              # for the count


def too_old() -> str:
    """The too-old stand-in written under packaging/out/day0/too-old (mounted read-only); its folder inside."""
    folder = DAY0 / "too-old"                                                # the folder put on the PATH
    folder.mkdir(parents=True, exist_ok=True)                                # made once
    (folder / "claude").write_text(TOO_OLD, encoding="utf-8")                # the script
    (folder / "claude").chmod(0o755)                                         # runnable by `smoke`
    return "/out/day0/too-old"                                               # as the container sees it


def states(system: str, p: dict, evidence: Path, claude: Path) -> int:
    """S1 (twice: the existing smoke, then the words and the picture), S2 and S3 in `system`; the failures."""
    paths = PKG.paths(system, p)                                             # the program, executable, resources
    tag, python = image(system), [PKG.PYTHON, "-I"]                          # the image; the copied interpreter
    runs = [("S1-smoke_app", [], [*python, "/src/packaging/smoke_app.py", *paths], "claude-absent"),
            ("S1", [], [], "claude-absent"),
            ("S2", ["-v", f"{claude}:/opt/claude/claude:ro"], ["--claude-dir", "/opt/claude"], "claude-not-logged-in"),
            ("S3", [], ["--claude-dir", too_old()], "claude-too-old")]       # label, mounts, arguments, the kind
    failed = 0                                                               # counted
    for state, mounts, extra, kind in runs:                                  # in turn
        label = f"{system}-{state}"                                          # the evidence's name
        argv = extra if state.endswith("smoke_app") else [*python, STATE, *paths, *extra, "--expect-kind", kind,
                                                          "--shot", f"/evidence/{label}.png"]  # smoke_state's line
        code = run(label, podman(tag, evidence, mounts, argv), evidence, {"system": system, "state": state})
        failed += code == 1 or code > 4                                      # 3 skipped, 4 recorded, not failures
    return failed                                                            # the count


def fuse_device() -> list[str]:
    """`--device /dev/fuse` when podman gives it to a rootless container with no capability added, else nothing."""
    line = ["podman", "run", "--rm", "--network=none", "--device", "/dev/fuse", image("appimage-noble"), "test", "-c",
            "/dev/fuse"]                                                     # a character device inside
    given = subprocess.run(line, capture_output=True, text=True, check=False)  # tried once
    print(f"smoke-systems: --device /dev/fuse rootless: exit {given.returncode} {given.stderr.strip()[:200]}", flush=True)
    return ["--device", "/dev/fuse"] if given.returncode == 0 else []        # given, or not


def direct(system: str, p: dict, evidence: Path) -> int:
    """The AppImage started as a person starts it: without and with libfuse 2, without and with /dev/fuse, and once
    with `--appimage-extract-and-run`; each outcome recorded."""
    device, name = fuse_device(), f"/opt/smoke/{PKG.artifact('appimage', p)}"  # the device when given; the file
    runs = [("direct-nolibfuse", False, [], []), ("direct-nolibfuse-dev", False, device, []),
            ("direct-libfuse", True, [], []), ("direct-libfuse-dev", True, device, []),
            ("extract-and-run", False, [], ["--direct-arg=--appimage-extract-and-run"])]  # label, fuse, device, word
    failed = 0                                                               # counted
    for state, fuse, dev, word in runs:                                      # in turn
        if dev == [] and state.endswith("-dev"):                             # the device was not given
            continue                                                         # said by fuse_device
        label = f"{system}-{state}"                                          # the evidence's name
        argv = [PKG.PYTHON, "-I", STATE, "--direct", name, *word, "--expect-kind", "claude-absent", "--shot",
                f"/evidence/{label}.png"]                                    # as a person starts it
        code = run(label, podman(image(system, fuse), evidence, dev, argv), evidence, {"system": system, "state": state})
        failed += code == 1 or code > 4                                      # 4: no window, recorded
    return failed                                                            # the count


INSTALL = """set -u
mkdir -p /tmp/agent/home; export HOME=/tmp/agent/home                   # the user's home, empty
/out/cache/smoke-python/bin/python3 -I -m http.server 8080 --bind 127.0.0.1 --directory /out/day0/www \\
  > /tmp/agent/server.log 2>&1 &                                         # the loopback «release»
for i in $(seq 1 50); do curl -fs -o /dev/null http://127.0.0.1:8080/ && break; sleep 0.2; done  # it answers
cd "$HOME"; set -x
U=http://127.0.0.1:8080/Asynchronousx/HAIDES/releases/latest/download
curl -fL -O "$U/SHA256SUMS"
F=$(grep '\\.AppImage$' SHA256SUMS | awk '{print $2}')
curl -fL -O "$U/$F"
grep '\\.AppImage$' SHA256SUMS | sha256sum -c -
mkdir -p ~/Applications
mv "$F" ~/Applications/
chmod +x ~/Applications/"$F"
ls -l ~/Applications
set +x
PY="/out/cache/smoke-python/bin/python3 -I /src/packaging/smoke_state.py"
$PY --work /tmp/agent --direct "$HOME/Applications/$F" --expect-kind claude-absent --shot /evidence/install-start.png
echo "the start as the prompt says: exit $?"
$PY --work /tmp/agent-x --direct "$HOME/Applications/$F" --direct-arg=--appimage-extract-and-run \\
  --expect-kind claude-absent --shot /evidence/install-extract-and-run.png
echo "the start with --appimage-extract-and-run: exit $?"
"""                                                                          # the prompt, step by step, then a start


def release_folder(p: dict) -> None:
    """packaging/out/day0/www/Asynchronousx/HAIDES/releases/latest/download: the three packages and SHA256SUMS."""
    folder = DAY0 / "www" / "Asynchronousx" / "HAIDES" / "releases" / "latest" / "download"  # the release's layout
    folder.mkdir(parents=True, exist_ok=True)                                # made once
    for kind in ("appimage", "deb", "rpm"):                                  # what SHA256SUMS lists
        name = PKG.artifact(kind, p)                                         # its file
        (folder / name).unlink(missing_ok=True)                              # an older link
        os.link(OUT / "packages" / name, folder / name)                      # this build's
    shutil.copyfile(OUT / "packages" / "SHA256SUMS", folder / "SHA256SUMS")  # the build's own list


def install(p: dict, evidence: Path) -> int:
    """The install prompt followed in an `appimage-noble` container (no libfuse 2, as a stock Ubuntu 24.04)."""
    release_folder(p)                                                        # the loopback «release»
    line = podman(image("appimage-noble"), evidence, [], ["sh", "-c", INSTALL])  # as its user, no network
    return int(run("appimage-noble-install", line, evidence, {"system": "appimage-noble", "state": "install"}) != 0)


def table(evidence: Path) -> str:
    """The results so far as a Markdown table: system, state, outcome, evidence."""
    words = {0: "pass", 1: "FAIL", 3: "skipped", 4: "no window (recorded)"}  # smoke_state's codes
    rows = ["| system | state | outcome | exit | evidence |", "|---|---|---|---|---|"]  # the head
    for line in (evidence / "results.jsonl").read_text(encoding="utf-8").splitlines():  # each run
        r = json.loads(line)                                                 # its record
        shot = f", {r['label']}.png" if (evidence / f"{r['label']}.png").exists() else ""  # its picture, if any
        rows.append(f"| {r['system']} | {r['state']} | {words.get(r['code'], 'FAIL (podman)')} | {r['code']} | "
                    f"{r['log']}{shot} |")                                   # one row
    return "\n".join(rows)                                                   # the table


def main(argv: list[str]) -> int:
    """The step asked for, on the systems named (all six when none); the number of runs that failed."""
    parser = argparse.ArgumentParser(prog="smoke_systems.py")                # the command line
    parser.add_argument("step", choices=("build", "states", "direct", "install", "table"))  # what to do
    parser.add_argument("systems", nargs="*")                                # which systems
    parser.add_argument("--evidence", type=Path, required=True)              # logs and pictures
    parser.add_argument("--claude", type=Path)                               # the Claude Code program, for S2
    args = parser.parse_args(argv)                                           # read
    systems = args.systems or list(SYSTEMS)                                  # all six when none
    if args.step == "states" and not (args.claude and args.claude.is_file()):  # S2 needs the program
        parser.error("states needs --claude <the Claude Code program file>")  # said
    if [s for s in systems if s not in SYSTEMS]:                             # `host` or a name unknown
        parser.error(f"systems are only {SYSTEMS}")                          # never the host
    args.evidence.mkdir(parents=True, exist_ok=True)                         # the folder
    args.evidence.chmod(0o777)                                               # written by the container's `smoke`
    p, failed = PKG.product(), 0                                             # names; the count
    for system in systems if args.step in ("build", "states", "direct") else []:  # per system
        if args.step == "build":                                             # the images
            failed += bool(build(system, p))                                 # the system's own
            ubuntu = system.startswith("appimage") and system.split("-")[1] in PKG.UBUNTU  # a new Ubuntu one
            failed += bool(build(system, p, fuse=True)) if ubuntu else 0     # and its twin
        elif args.step == "states":                                          # S1, S2, S3
            failed += states(system, p, args.evidence, args.claude)          # the failures
        elif system.startswith("appimage") and system.split("-")[1] in PKG.UBUNTU:  # direct: Ubuntu AppImage only
            failed += direct(system, p, args.evidence)                       # the failures
    failed += install(p, args.evidence) if args.step == "install" else 0     # the prompt, followed
    print(table(args.evidence) if args.step == "table" else f"smoke-systems: {failed} failed", flush=True)
    return failed                                                            # 0 when none failed


if __name__ == "__main__":                                                   # on the host
    sys.exit(main(sys.argv[1:]))                                             # the number that failed
