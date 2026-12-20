"""The three packages' smokes, on the host: `python packaging/smoke_packages.py [<system>…]`,
systems `deb-jammy`, `deb-noble`, `rpm-fedora`, `appimage-fedora` (in a container each) and `host` (the one run of
the extracted AppImage on this host); none named: all five, in that order.

A container system first gets a throwaway image of its own, `localhost/ade-build:smoke-<system>`, built from a
stock base by digest: the package installed as a person installs it (the deb by apt from the dated snapshot of
Ubuntu's archive, through the pinned CA root; the rpm by dnf from Fedora's live repositories, which have no dated
snapshot), or, for the AppImage, the libraries an AppImage expects of its system; an Xvfb for the display check; a non-root user,
`smoke`. The smoke (`smoke_app.py`) then runs in a `podman run --rm` of it as that user, `--network none`, no
capability added, the worktree and packaging/out mounted read-only; its interpreter is the build image's copy under
packaging/out/cache (it has aiohttp, for the debugging port). The host run extracts the AppImage under
packaging/out/host and starts it with an emptied environment (its own folders there, the stand-in SHELL, no
display), its sandbox on; there it is the worktree's own interpreter. Exit code: the number of systems that failed.
The pinned CA root the deb images need is taken from the build image when `packaging/out/cache` lacks it (nothing in
the tree writes it: the root is only added inside that image). Run `smoke_backend.py` first: it makes
the interpreter's copy these smokes use.
"""
from __future__ import annotations

import json                                                                  # product.json
import os                                                                    # hard links
import subprocess                                                            # podman, the host run
import sys                                                                   # the exit code
from pathlib import Path                                                     # the tree

REPO = Path(__file__).resolve().parents[1]                                   # the repository's root
OUT = REPO / "packaging" / "out"                                             # mounted read-only in the smokes
UBUNTU = {"jammy": "docker.io/library/ubuntu@sha256:b000e69a50ff940390233025e7a337fb8469b509e2334fa4d018ac30f3e18cdb",
          "noble": "docker.io/library/ubuntu@sha256:562111b88caa79c71391c0c4d3c2114a7d5c35915c20561fd893cb1e07929e6b"}
FEDORA = "registry.fedoraproject.org/fedora@sha256:79a29f94101a104e1710b8b512df2b31121d9b2fa3963f925e0a939fd9154800"
SNAPSHOT = "https://snapshot.ubuntu.com/ubuntu/20261128T000000Z"             # the build image's own snapshot
CA = "-o Acquire::https::CaInfo=/etc/apt/isrg-root-x1.pem"                   # the pinned root, as in the build image
APPIMAGE_LIBS = ("gtk3 nss alsa-lib mesa-libgbm libXScrnSaver libXtst at-spi2-core libdrm libxkbcommon "
                 "util-linux")                                               # what an Electron AppImage expects
PYTHON = "/out/cache/smoke-python/bin/python3"                               # the build image's interpreter, copied
BUILD_IMAGE = "localhost/ade-build:jammy"                                    # where the pinned CA root lives
CA_ROOT = OUT / "cache" / "isrg-root-x1.pem"                                 # its copy, for the deb images


def product() -> dict:
    """The slug, the name and the version: the artifacts' names and the install's folder."""
    fields = json.loads((REPO / "product.json").read_text(encoding="utf-8"))  # the product's one file
    version = next(line.split('"')[1] for line in (REPO / "pyproject.toml").read_text().splitlines()
                   if line.startswith("version = "))                         # `version = "x.y.z"`
    return {"slug": fields["slug"], "name": fields["name"], "version": version}  # what the names need


def artifact(kind: str, p: dict) -> str:
    """The artifact's file name for `kind`."""
    return {"deb": f"{p['name']}_{p['version']}_amd64.deb", "rpm": f"{p['name']}-{p['version']}.x86_64.rpm",
            "appimage": f"{p['name']}-{p['version']}-x86_64.AppImage"}[kind]  # the agreed names: the product's name


def containerfile(system: str, p: dict) -> str:
    """The throwaway image of `system`: its base by digest, the package (or the AppImage's libraries), Xvfb, a user."""
    kind, base = system.split("-")                                           # `deb-jammy` → deb, jammy
    name = artifact(kind, p)                                                 # the file copied in
    head = f"FROM {UBUNTU[base] if kind == 'deb' else FEDORA}\nCOPY {name} /opt/smoke/{name}\n"  # base, the package
    if kind == "deb":                                                        # apt from the snapshot
        install = ("COPY isrg-root-x1.pem /etc/apt/isrg-root-x1.pem\n"
                   "RUN chmod 644 /etc/apt/isrg-root-x1.pem && (mv /etc/apt/sources.list.d/ubuntu.sources /root/ "
                   "2>/dev/null || true) && printf 'deb " + SNAPSHOT + " %s main universe\\n' "
                   f"{base} {base}-updates {base}-security > /etc/apt/sources.list && apt-get -q {CA} update && "
                   f"DEBIAN_FRONTEND=noninteractive apt-get -q {CA} install -y /opt/smoke/{name} xvfb\n")
    elif kind == "rpm":                                                      # dnf, live repositories
        install = f"RUN dnf install -y -q /opt/smoke/{name} xorg-x11-server-Xvfb && dnf clean all\n"
    else:                                                                    # the AppImage: what it expects
        install = (f"RUN chmod 755 /opt/smoke/{name} && dnf install -y -q {APPIMAGE_LIBS} xorg-x11-server-Xvfb "
                   "&& dnf clean all\n")                                     # nothing of the app installed
    return head + install + "RUN useradd --create-home smoke\n"              # the non-root user


def ca_root() -> bytes:
    """The pinned CA root (ISRG Root X1), from packaging/out/cache, taken from the build image when missing there."""
    if not CA_ROOT.exists():                                                 # a fresh worktree: nothing wrote it
        line = ["podman", "run", "--rm", "--http-proxy=false", "--network=none", BUILD_IMAGE,
                "cat", "/etc/apt/isrg-root-x1.pem"]                          # the image's own copy, added by checksum
        root = subprocess.run(line, capture_output=True, check=True).stdout  # its bytes
        CA_ROOT.parent.mkdir(parents=True, exist_ok=True)                    # the cache folder
        CA_ROOT.write_bytes(root)                                            # kept for the next build
    return CA_ROOT.read_bytes()                                              # the root


def build(system: str, p: dict) -> int:
    """`localhost/ade-build:smoke-<system>`, from a context of its own under packaging/out/smoke/<system>."""
    context = OUT / "smoke" / system                                         # the build's context
    context.mkdir(parents=True, exist_ok=True)                               # made once
    name = artifact(system.split("-")[0], p)                                 # the package
    (context / name).unlink(missing_ok=True)                                 # a link to an older build's file
    os.link(OUT / "packages" / name, context / name)                         # this build's, no copy of 100 MB
    (context / "isrg-root-x1.pem").write_bytes(ca_root())                    # the root
    (context / "Containerfile").write_text(containerfile(system, p), encoding="utf-8")  # its recipe
    line = ["podman", "build", "--http-proxy=false", "--pull=missing", "-t", f"localhost/ade-build:smoke-{system}",
            "-f", str(context / "Containerfile"), str(context)]              # no host variable, by digest
    return subprocess.run(line, check=False).returncode                      # its exit code


def paths(system: str, p: dict) -> list[str]:
    """`smoke_app.py`'s paths for `system`: the program started, the executable, the resources."""
    if system.startswith("appimage"):                                        # extracted in the container's /tmp
        root = "/tmp/smoke/squashfs-root"                                    # where its runtime extracts
        return ["--appimage", f"/opt/smoke/{artifact('appimage', p)}", "--appdir", root, "--start",
                f"{root}/AppRun", "--executable", f"{root}/{p['slug']}", "--resources", f"{root}/resources"]
    return ["--start", f"/usr/bin/{p['slug']}", "--executable", f"/usr/bin/{p['slug']}",  # the installed link
            "--resources", f"/opt/{p['name']}/resources"]                    # the install's folder


def contained(system: str, p: dict) -> int:
    """The smoke in a throwaway container of the system's image: `smoke`, no network, both mounts read-only."""
    code = build(system, p)                                                  # the image first
    if code:                                                                 # it failed
        return code                                                          # said by podman
    line = ["podman", "run", "--rm", "--init", "--http-proxy=false", "--network=none", "--security-opt",
            "label=disable", "--user", "smoke",                              # an init reaps orphans, as a desktop's
            "-v", f"{REPO}:/src:ro", "-v", f"{OUT}:/out:ro", f"localhost/ade-build:smoke-{system}",  # read-only
            PYTHON, "-I", "/src/packaging/smoke_app.py", *paths(system, p)]  # the checks
    print(f"smoke-packages: {system}", flush=True)                           # which one
    return subprocess.run(line, check=False).returncode                      # its exit code


def host(p: dict) -> int:
    """The one run on this host: the AppImage extracted under packaging/out/host, sandbox on, no display."""
    work = OUT / "host"                                                      # its own folders, ignored by git
    root = work / "squashfs-root"                                            # where its runtime extracts
    line = [sys.executable, "-I", str(REPO / "packaging" / "smoke_app.py"), "--host", "--work", str(work),
            "--appimage", str(OUT / "packages" / artifact("appimage", p)), "--appdir", str(root),
            "--start", str(root / "AppRun"), "--executable", str(root / p["slug"]),
            "--resources", str(root / "resources")]                          # as in the container
    print("smoke-packages: host (the extracted AppImage, sandbox on, a machine that is not clean)", flush=True)
    return subprocess.run(line, check=False).returncode                      # its exit code


def main(argv: list[str]) -> int:
    """Each system asked for (all when none), in order; the number that failed."""
    p = product()                                                            # names and folders
    systems = argv or ["deb-jammy", "deb-noble", "rpm-fedora", "appimage-fedora", "host"]  # the default order
    failed = []                                                              # the ones that did not pass
    for system in systems:                                                   # in turn
        code = host(p) if system == "host" else contained(system, p)         # its smoke
        print(f"smoke-packages: {system}: exit code {code}", flush=True)     # said
        failed += [system] if code else []                                   # counted
    print(f"smoke-packages: {len(systems) - len(failed)} of {len(systems)} passed; failed: {failed}", flush=True)
    return len(failed)                                                       # 0 when all passed


if __name__ == "__main__":                                                   # on the host
    sys.exit(main(sys.argv[1:]))                                             # the number that failed
