"""The three packages' inspection, run INSIDE the build image by `build_inside.py packages`
after the builder, never on the host: `python3 -I /src/packaging/inspect_packages.py <slug> <version> <folder>`.

For each package, as the builder wrote it: its name and version (the slug and `pyproject.toml`'s, injected), the
executable named by the slug, `resources/product.json`, and `resources/backend` holding every file and symbolic link
of the frozen folder's manifest (`/out/dist/backend.manifest`) with the same permission bits (the executable bit of
`ade` among them) and the same link targets, and nothing else; and, in the app's archive (`resources/app.asar`, read
from the extracted AppImage, or from the deb or the rpm when no AppImage was built), no file of the app's `test/`. The
AppImage is extracted in the container's /tmp (`--appimage-extract`: a container has no FUSE). Exit code 1 when any of
it is not so, every difference named.

The archive holds the shell's modules (the `.js` files at the top of the app's copy,
/out/work/app), its `package.json` and `node_modules/` with exactly the production packages of the copy's lockfile
by name (the dependency and its own dependencies, listed: they go to the third-party notices later; the builder may
hoist a nested one), never `electron`, and no
`node_modules/` at all for an app with no lockfile; a normal build's resources hold no feed file (`app-update.yml`) and
no `package-type`; a feed build's hold `app-update.yml`, the AppImage no `package-type`, the deb `deb`, the rpm `rpm`.
`python3 -I inspect_packages.py <slug> <version> <folder> [<targets> <feed|nofeed> [<name>]]` (`<name>`, the
product's name, begins the packages' file names; the slug when left out). Each package also holds the
repository's `LICENSE`, `NOTICE` and `THIRD_PARTY_NOTICES.md` in its resources (byte for byte), Electron's
`LICENSE.electron.txt` and `LICENSES.chromium.html` beside the executable, a licence file in each package of the app's
archive (or, for a package that ships none, its licence text under a heading of its name and version in the package's
own `THIRD_PARTY_NOTICES.md`), and its icons: the AppImage its `.DirIcon`, the deb and the rpm the eight hicolor sizes
and a desktop entry whose `Icon=` names one of them. The deb's `License` field and the rpm's `License` tag state
`pyproject.toml`'s licence id.
"""
from __future__ import annotations

import io                                                                    # one member of a package's archive
import json                                                                  # the app archive's header
import re                                                                    # the listings
import struct                                                                # the app archive's sizes
import subprocess                                                            # dpkg-deb, rpm, the AppImage
import sys                                                                   # the exit code
import tarfile                                                               # the deb's and the rpm's files
import tomllib                                                               # pyproject.toml's licence id
from pathlib import Path                                                     # the tree

MANIFEST = Path("/out/dist/backend.manifest")                                # written by `build_inside.py backend`
COPY = Path("/out/work/app")                                                 # the app's copy the builder packed
FEED_FILE, TYPE_FILE = "app-update.yml", "package-type"                     # the updater's two files in resources
DEB_LINE = re.compile(r"^(\S{10})\s+\S+\s+\d+\s+\S+\s+\S+\s+\./(.*?)(?: -> (.*))?$")  # `dpkg-deb -c`
RPM_LINE = re.compile(r"^(\S{10})\s+\d+\s+\S+\s+\S+\s+\d+\s+\S+\s+\d+\s+\S+\s+/(.*?)(?: -> (.*))?$")  # `rpm -qlvp`
KINDS = {"-": "f", "l": "l", "d": "d"}                                       # ls's first letter → the manifest's
REPO = Path(__file__).resolve().parents[1]                                   # the tree, /src in the image
NOTICES = ("LICENSE", "NOTICE", "THIRD_PARTY_NOTICES.md")                   # the repository's three, in resources/
BESIDE = ("LICENSE.electron.txt", "LICENSES.chromium.html")                 # Electron's own, beside the executable
SIZES = (16, 24, 32, 48, 64, 128, 256, 512)                                  # the hicolor sizes each package carries
LICENCE_FILE = re.compile(r"^(LICEN[CS]E|COPYING)", re.IGNORECASE)           # a package's licence file, by name
SHIPPED_NOTICES = "resources/THIRD_PARTY_NOTICES.md"                         # the package's own copy, under its root


def perm(text: str) -> int:
    """`rwxr-xr-x` (nine letters) as permission bits."""
    return sum(1 << (8 - i) for i, letter in enumerate(text) if letter != "-")  # each letter set is one bit


def expected() -> dict[str, tuple[str, int, str]]:
    """The frozen folder's files and links: path → (kind, permission bits, link target or "")."""
    found = {}                                                               # path → entry
    for line in MANIFEST.read_text(encoding="utf-8").splitlines():           # `kind mode size hash|target path`
        kind, mode, _size, extra, path = line.split(" ", 4)                  # the five fields
        if kind in ("f", "l"):                                               # folders are not compared
            found[path] = (kind, int(mode, 8) & 0o777, extra if kind == "l" else "")  # what must arrive
    return found                                                             # read by `compare`


def from_listing(lines: list[str], pattern: re.Pattern) -> dict[str, tuple[str, int, str]]:
    """A package's listing as path (from the root) → (kind, permission bits, link target or "")."""
    found = {}                                                               # path → entry
    for line in lines:                                                       # one entry per line
        match = pattern.match(line)                                          # `perms … path [-> target]`
        if match:                                                            # a file, a link or a folder
            mode, path, target = match.groups()                              # its three parts
            # Kind, permission bits, link target
            found[path.rstrip("/")] = (KINDS.get(mode[0], "?"), perm(mode[1:]), target or "")
    return found                                                             # read by `compare`


def from_tree(root: Path) -> dict[str, tuple[str, int, str]]:
    """An extracted tree as path (from `root`) → (kind, permission bits, link target or "")."""
    found = {}                                                               # path → entry
    for path in root.rglob("*"):                                             # every path
        rel, mode = str(path.relative_to(root)), path.lstat().st_mode & 0o777  # where; its bits
        if path.is_symlink():                                                # a link
            found[rel] = ("l", mode, str(path.readlink()))                   # its target
        else:                                                                # a folder or a file
            found[rel] = ("d" if path.is_dir() else "f", mode, "")           # no target
    return found                                                             # read by `compare`


def compare(label: str, entries: dict, slug: str) -> list[str]:
    """What differs between a package's entries and the frozen folder, named; [] when nothing does."""
    # The install root: the prefix of resources/product.json
    roots = {p[: -len("resources/product.json")] for p in entries if p.endswith("resources/product.json")}
    if len(roots) != 1:                                                      # none, or two installs
        return [f"{label}: resources/product.json found {len(roots)} times"]  # nothing else can be read
    root = roots.pop()                                                       # e.g. `opt/ADE/`, or "" (AppImage)
    # The executable named by the slug, at the install root
    wrong = [] if entries.get(f"{root}{slug}", ("?",))[0] == "f" else [f"{label}: no executable {root}{slug}"]
    backend = {p[len(f"{root}resources/backend/"):]: e for p, e in entries.items()  # under resources/backend
               if p.startswith(f"{root}resources/backend/") and e[0] != "d"}  # files and links
    shown = backend.get("ade", ("?", 0, ""))                                 # the backend's executable
    print(f"inspect: {label}: {root}resources/backend/ade is {shown[0]} {oct(shown[1])}")  # its bit, said
    for path, want in expected().items():                                    # each of the frozen folder
        got = backend.pop(path, None)                                        # taken off: what remains is extra
        if got != want:                                                      # missing, or another kind, mode, target
            # Missing, or another kind, mode or target
            wrong.append(f"{label}: backend/{path}: {got} where the frozen folder has {want}")
    # Extra files the frozen folder does not have
    wrong += [f"{label}: backend/{path} is not in the frozen folder" for path in sorted(backend)]
    return wrong                                                             # every difference


def run(argv: list) -> str:
    """A tool's standard output (it must succeed)."""
    # Its output; a failure raises
    return subprocess.run([str(a) for a in argv], capture_output=True, text=True, check=True).stdout


def deb(path: Path, slug: str, version: str) -> list[str]:
    """The deb: its control fields, then its files."""
    fields = run(["dpkg-deb", "-f", path, "Package", "Version", "Maintainer", "Homepage", "Description", "License"])
    print(f"inspect: deb {path.name}: " + "; ".join(fields.strip().splitlines()))  # said
    # Package and Version as injected
    agreed = f"Package: {slug}\nVersion: {version}\n" in fields                # the first two fields, as given
    wrong = [] if agreed else [f"deb: Package/Version are not {slug} {version}"]  # named
    synopsis = re.search(r"^Description: *(.*)$", fields, re.MULTILINE)      # its first line
    wrong += [] if synopsis and synopsis.group(1).strip() else ["deb: the Description is empty"]  # pyproject's
    stated = re.search(r"^License: *(.*)$", fields, re.MULTILINE)            # the licence it states, if any
    wrong += licence_wrong("deb", path, stated.group(1).strip() if stated else "")  # pyproject's id
    entries = from_listing(run(["dpkg-deb", "-c", path]).splitlines(), DEB_LINE)  # its files
    return wrong + compare("deb", entries, slug) + payload_wrong("deb", path, entries, slug)  # compared, then checked


def rpm(path: Path, slug: str, version: str) -> list[str]:
    """The rpm: its header, then its files."""
    # Name, version, URL, packager, summary and licence, one per line (the licence last: the others keep their index)
    header = run(["rpm", "-qp", "--qf", "%{NAME}\n%{VERSION}\n%{URL}\n%{PACKAGER}\n%{SUMMARY}\n%{LICENSE}\n",
                  path]).splitlines()                                        # six lines
    # Said
    print(f"inspect: rpm {path.name}: name {header[0]}, version {header[1]}, url {header[2]}, packager {header[3]}, "
          f"summary {header[4]}, licence {header[5]}")                       # said
    # Name and version as injected
    wrong = [] if header[:2] == [slug, version] else [f"rpm: name/version are {header[:2]}, not {slug} {version}"]
    wrong += [] if header[4].strip() not in ("", "_") else [f"rpm: the Summary is {header[4]!r}"]  # pyproject's
    wrong += licence_wrong("rpm", path, header[5].strip())                   # pyproject's id
    entries = from_listing(run(["rpm", "-qlvp", path]).splitlines(), RPM_LINE)  # its files
    return wrong + compare("rpm", entries, slug) + payload_wrong("rpm", path, entries, slug)  # compared, then checked


def licence_wrong(kind: str, path: Path, licence: str) -> list[str]:
    """The licence a deb (its `License` field) or an rpm (its `License` tag) states, `licence`, against
    `pyproject.toml`'s id; the difference named with the package's file, [] when they agree."""
    wanted = tomllib.loads((REPO / "pyproject.toml").read_text(encoding="utf-8"))["project"]["license"]  # the id
    if licence == wanted:                                                    # as stated once
        return []                                                            # nothing to say
    return [f"{kind}: {path.name} states the licence {licence!r}, not {wanted}"]  # named


def notices_wrong(label: str, entries: dict, read) -> list[str]:
    """`resources/` holds the repository's `LICENSE`, `NOTICE` and `THIRD_PARTY_NOTICES.md` byte for byte (`read`
    gives a member's bytes), Electron's two files stand beside the executable; each one missing or differing named."""
    roots = {p[: -len("resources/product.json")] for p in entries if p.endswith("resources/product.json")}
    root = roots.pop() if len(roots) == 1 else ""                            # the install root (compare names a doubt)
    wrong = []                                                               # every difference
    for name in NOTICES:                                                     # the three
        path = f"{root}resources/{name}"                                     # where the builder copies it
        if path not in entries:                                              # left out
            wrong.append(f"{label}: no {path}")                              # named
        elif read(path) != (REPO / name).read_bytes():                       # another text than the repository's
            wrong.append(f"{label}: {path} is not the repository's")         # named
    return wrong + [f"{label}: no {root}{name}" for name in BESIDE if f"{root}{name}" not in entries]


def printed_under_its_name(name: str, notices: str) -> bool:
    """Whether the notices' text holds a licence-text section for `name`: a heading `### <name> <version>` followed by
    a ```text block before the next heading (a table row naming the package says nothing of its text)."""
    heading = re.search(rf"^### {re.escape(name)} [0-9][^\s]*\n", notices, re.MULTILINE)  # its own heading
    if heading is None:                                                      # none: a row alone, or nothing
        return False                                                         # not covered
    section = re.split(r"^#", notices[heading.end():], maxsplit=1, flags=re.MULTILINE)[0]  # to the next heading
    return "\n```text\n" in f"\n{section}"                                   # a text under it


def archive_licences_wrong(header: dict, modules: list[str], notices: str) -> list[str]:
    """Each production package in the app's archive keeps a licence file (`LICENSE*`, `LICENCE*`, `COPYING*`) in its
    folder, found where the lockfile puts it or hoisted to the archive's top; or, for one that ships none, the
    package's own notices (`notices`, its text) print its licence text under a heading of its name and version."""
    def folder(path: str) -> dict:                                           # a package's files in the header, or {}
        files = header.get("files", {})                                      # from the top
        for part in path.split("/"):                                         # node_modules, a, node_modules, c
            files = (files.get(part) or {}).get("files") or {}               # one level down; {} when not there
        return files                                                         # its folder
    wrong = []                                                               # every package without one
    for module in modules:                                                   # the lockfile's
        files = folder(module) or folder(f"node_modules/{module.split('node_modules/')[-1]}")  # or hoisted
        if not any(LICENCE_FILE.match(name) for name in files) and not printed_under_its_name(
                module.split("node_modules/")[-1], notices):                 # no licence file, no text printed
            wrong.append(f"app.asar: {module} keeps no licence file")        # named
    return wrong                                                             # empty when each keeps one


def icons_wrong(label: str, entries: dict, slug: str, desktop: "str | None") -> list[str]:
    """The AppImage holds its `.DirIcon`; a deb or an rpm the hicolor PNG at each of the eight sizes and a desktop entry
    (`desktop`, its text or None) whose `Icon=` names one of its icons; each difference named."""
    if label == "AppImage":                                                  # the AppImage's own icon
        return [] if ".DirIcon" in entries else ["AppImage: no .DirIcon"]    # at the top of its tree
    wrong = [f"{label}: no {p}" for n in SIZES if (p := f"usr/share/icons/hicolor/{n}x{n}/apps/{slug}.png") not in entries]
    if desktop is None:                                                      # no desktop entry
        return wrong + [f"{label}: no usr/share/applications/{slug}.desktop"]  # nothing names the icon
    icon = re.search(r"^Icon=(.*)$", desktop, re.MULTILINE)                  # the name it asks for
    named = icon.group(1).strip() if icon else ""                            # or none
    if not any(p.startswith("usr/share/icons/hicolor/") and p.endswith(f"/apps/{named}.png") for p in entries):
        wrong.append(f"{label}: the desktop entry's Icon={named} names no icon of the package")  # named
    return wrong                                                             # every difference


def desktop_wrong(label: str, slug: str, desktop: "str | None") -> list[str]:
    """A deb's or an rpm's desktop entry (`desktop`, its text, or None: `icons_wrong` names a missing one) names the
    window's class, `StartupWMClass=<slug>` (the dock groups the window under the entry), and holds `Development` in
    `Categories=`; each difference named."""
    if desktop is None:                                                      # said by `icons_wrong`
        return []                                                            # nothing to read
    keys = dict(line.split("=", 1) for line in desktop.splitlines() if "=" in line)  # key → value, as written
    named = keys.get("StartupWMClass", "").strip() == slug                   # the window's class, the slug
    wrong = [] if named else [f"{label}: the desktop entry has no StartupWMClass={slug}"]  # or named
    if "Development" not in keys.get("Categories", "").split(";"):           # the builder's default is «Utility»
        wrong.append(f"{label}: the desktop entry's Categories= holds no Development")  # named
    return wrong                                                             # every difference


def appimage_entry_wrong(desktop: "str | None", slug: str) -> list[str]:
    """The AppImage's own desktop entry (`desktop`, its text, or None) exists and its `Exec=` adds no option to `AppRun`:
    a tool or an agent that copies it into the menu keeps its options, and the shell refuses to start with
    `--no-sandbox` (the builder's default there, turned off by `appImage.executableArgs: []`); each difference named."""
    if desktop is None:                                                      # none at the top of its tree
        return [f"AppImage: no {slug}.desktop"]                              # named
    keys = dict(line.split("=", 1) for line in desktop.splitlines() if "=" in line)  # key → value, as written
    run = keys.get("Exec", "").split()                                       # the command, word by word
    return [] if run == ["AppRun", "%U"] else [f"AppImage: its desktop entry's Exec={' '.join(run)}, not AppRun %U"]


def payload_wrong(kind: str, path: Path, entries: dict, slug: str) -> list[str]:
    """A deb's or an rpm's licence files, icons and desktop entry, read from its payload, against their rules."""
    desktop = member(kind, path, f"/usr/share/applications/{slug}.desktop")  # its desktop entry, or None
    text = desktop.decode("utf-8", "replace") if desktop is not None else None  # as written
    return notices_wrong(kind, entries, lambda rel: member(kind, path, f"/{rel}")) + icons_wrong(
        kind, entries, slug, text) + desktop_wrong(kind, slug, text)         # each rule


def member(kind: str, path: Path, wanted: str) -> "bytes | None":
    """One file of a deb's or an rpm's payload (`wanted` ends the member's path), or None when it has none."""
    if kind == "deb":                                                        # dpkg-deb's tar of the files
        stream = subprocess.run(["dpkg-deb", "--fsys-tarfile", str(path)], capture_output=True, check=True).stdout
    else:                                                                    # rpm2archive's tar of the payload
        with open(path, "rb") as source:                                     # the rpm itself
            stream = subprocess.run(["rpm2archive", "-n", "-"], stdin=source, capture_output=True, check=True).stdout
    with tarfile.open(fileobj=io.BytesIO(stream)) as archive:                # read in memory
        for info in archive:                                                 # each member
            if info.isfile() and info.name.endswith(wanted):                 # the one asked for
                return archive.extractfile(info).read()                      # its bytes
    return None                                                              # not there


def feed_wrong(label: str, has_feed_file: bool, package_type: "str | None", feed: bool, kind: str) -> list[str]:
    """What differs from the rule of the updater's two files: a normal build has neither; a feed build has
    `app-update.yml`, and `package-type` only in the deb (`deb`) and the rpm (`rpm`), never in the AppImage."""
    wrong = [] if has_feed_file == feed else [f"{label}: resources/{FEED_FILE} is {'missing' if feed else 'there'}"]
    want = kind if feed and kind in ("deb", "rpm") else None                 # the deb's and the rpm's own type
    if package_type != want:                                                 # another target's, or none where needed
        wrong.append(f"{label}: resources/{TYPE_FILE} is {package_type!r}, wanted {want!r}")  # named
    return wrong                                                             # every difference


def archive_header(data: bytes) -> dict:
    """An asar archive's header (two Chromium pickles, then a JSON header)."""
    length = struct.unpack_from("<I", data, 12)[0]                           # the header string's length
    return json.loads(data[16:16 + length].decode("utf-8"))                  # its JSON


def archive_modules(header: dict) -> list[str]:
    """Every package folder under `node_modules/` in an asar header, nested ones included, as a lockfile names
    them (`node_modules/a`, `node_modules/@s/b`, `node_modules/a/node_modules/c`)."""
    found = []                                                               # the packages
    def walk(files: dict, prefix: str) -> None:                              # one folder's `node_modules`
        for name, entry in (files.get("node_modules", {}).get("files") or {}).items():  # each package or scope
            inner = entry.get("files") or {}                                 # its folder
            for pkg, sub in ([(f"{name}/{s}", inner[s].get("files") or {}) for s in inner] if name.startswith("@")
                             else [(name, inner)]):                          # a scope holds packages
                found.append(f"{prefix}node_modules/{pkg}")                  # named as the lockfile does
                walk(sub, f"{prefix}node_modules/{pkg}/")                    # its own nested ones
    walk(header.get("files", {}), "")                                        # from the archive's top
    return sorted(found)                                                     # in order


def lock_modules(lock: dict) -> list[str]:
    """The production packages of a lockfile (`npm ci --omit=dev` installs these): every `node_modules/…` entry not
    marked `dev` or `devOptional`."""
    return sorted(key for key, entry in lock.get("packages", {}).items()
                  if key.startswith("node_modules/") and not entry.get("dev") and not entry.get("devOptional"))


def archive_wrong(header: dict, scripts: list[str], modules: list[str]) -> list[str]:
    """What differs in the app's archive: its top holds the app's `.js` modules, `package.json`, no `test/`, and
    `node_modules/` exactly when the app has production packages, which are exactly `modules` by name (the builder
    hoists a nested package to the top where no other holds its name: seen with `electron-updater`'s own `semver`),
    never `electron`."""
    top = sorted(header.get("files", {}))                                    # the archive's top level
    print(f"inspect: app.asar holds {top}")                                  # said
    wrong = [] if "package.json" in top else ["app.asar: no package.json"]   # not an app
    wrong += ["app.asar: the app's test/ was packaged"] if "test" in top else []  # left out
    shipped = sorted(name for name in top if name.endswith(".js"))           # the modules packed
    wrong += [] if shipped == sorted(scripts) else [f"app.asar: modules {shipped}, the app's are {sorted(scripts)}"]
    packed = archive_modules(header)                                         # the packages packed
    print(f"inspect: app.asar node_modules ({len(packed)}): {[m.split('node_modules/')[-1] for m in packed]}")  # listed
    wrong += [f"app.asar: {m} is packaged" for m in packed if m.split("node_modules/")[-1] == "electron"]  # never
    names = sorted(m.split("node_modules/")[-1] for m in packed)             # by name: the builder may hoist a
    wanted = sorted(m.split("node_modules/")[-1] for m in modules)           # nested package to the top
    if names != wanted:                                                      # more, fewer or other packages
        wrong.append(f"app.asar: node_modules differ: extra {sorted(set(names) - set(wanted))}, "
                     f"missing {sorted(set(wanted) - set(names))}")         # named
    if not modules and "node_modules" in top:                                # an app with no dependency
        wrong.append("app.asar: node_modules/ is there for an app with no dependency")  # never
    return wrong                                                             # every difference


def app_expected() -> "tuple[list[str], list[str]]":
    """The app copy's `.js` modules and its lockfile's production packages (none without a lockfile)."""
    scripts = [p.name for p in COPY.glob("*.js")]                            # the shell's modules
    lock = COPY / "package-lock.json"                                        # the stand-in has none
    return scripts, lock_modules(json.loads(lock.read_text(encoding="utf-8"))) if lock.exists() else []


def appimage(path: Path, slug: str, feed: bool) -> "tuple[list[str], bytes]":
    """The AppImage, extracted in the container's /tmp: its runtime, its files, its updater's files; its archive."""
    work = Path("/tmp/inspect-appimage")                                     # the container's own
    work.mkdir(parents=True, exist_ok=True)                                  # made once
    copy = work / path.name                                                  # the mount is not where it extracts
    copy.write_bytes(path.read_bytes())                                      # a copy
    copy.chmod(0o755)                                                        # runnable
    asked = subprocess.run([str(copy), "--appimage-version"], capture_output=True, text=True, check=False)  # asked
    runtime = (asked.stdout + asked.stderr).strip() or "(no answer)"         # it answers on standard error
    subprocess.run([str(copy), "--appimage-extract"], cwd=work, capture_output=True, check=True)  # squashfs-root
    print(f"inspect: AppImage {path.name}: runtime {runtime}, extracted with --appimage-extract")  # said
    tree = work / "squashfs-root"                                            # the extracted tree
    kind = tree / "resources" / TYPE_FILE                                    # the updater's type file
    entries = from_tree(tree)                                                # its files
    wrong = compare("AppImage", entries, slug) + feed_wrong("AppImage", (tree / "resources" / FEED_FILE).exists(),
        kind.read_text().strip() if kind.exists() else None, feed, "appimage")  # files, then the updater's
    read = lambda rel: (tree / rel).read_bytes() if (tree / rel).is_file() else None  # a file of the tree
    wrong += notices_wrong("AppImage", entries, read) + icons_wrong("AppImage", entries, slug, None)  # G8, the icon
    own = read(f"{slug}.desktop")                                            # its own desktop entry, or None
    wrong += appimage_entry_wrong(own.decode("utf-8", "replace") if own is not None else None, slug)  # no option added
    return wrong, (tree / "resources" / "app.asar").read_bytes()             # and its archive


def updater_files(kind: str, path: Path, feed: bool) -> list[str]:
    """A deb's or an rpm's two updater files, read from its payload, against the rule."""
    yml = member(kind, path, f"/resources/{FEED_FILE}")                      # the feed file
    typed = member(kind, path, f"/resources/{TYPE_FILE}")                    # the type file
    print(f"inspect: {kind}: {FEED_FILE} {'there' if yml is not None else 'none'}, {TYPE_FILE} "
          f"{typed.decode().strip() if typed is not None else 'none'}")      # said
    return feed_wrong(kind, yml is not None, typed.decode().strip() if typed is not None else None, feed, kind)


def main(argv: list[str]) -> int:
    """Inspect the packages of `<slug>` `<version>` in `<folder>` (the targets asked, a feed build or not); exit code
    1 when anything differs."""
    slug, version, folder = argv[0], argv[1], Path(argv[2])                  # the names, where
    name = argv[5] if len(argv) > 5 else slug                                # the files' first word: the product's name
    targets = argv[3].split(",") if len(argv) > 3 else ["appimage", "deb", "rpm"]  # the three by default
    feed = len(argv) > 4 and argv[4] == "feed"                               # a test build with a feed
    wrong, asar, notices = [], None, None                                    # differences; the archive; the notices
    if "appimage" in targets:                                                # the AppImage
        wrong, asar = appimage(folder / f"{name}-{version}-x86_64.AppImage", slug, feed)
        shipped = Path("/tmp/inspect-appimage/squashfs-root") / SHIPPED_NOTICES  # its extracted copy
        notices = shipped.read_bytes() if shipped.is_file() else None        # read where it was extracted
    if "deb" in targets:                                                     # the deb
        path = folder / f"{name}_{version}_amd64.deb"                        # its file
        wrong += deb(path, slug, version) + updater_files("deb", path, feed)  # its fields, files, updater's files
        asar = asar or member("deb", path, "/resources/app.asar")            # its archive, without an AppImage
        notices = notices or member("deb", path, f"/{SHIPPED_NOTICES}")      # its notices, likewise
    if "rpm" in targets:                                                     # the rpm
        path = folder / f"{name}-{version}.x86_64.rpm"                       # its file
        wrong += rpm(path, slug, version) + updater_files("rpm", path, feed)  # its fields, files, updater's files
        asar = asar or member("rpm", path, "/resources/app.asar")            # its archive, without the others
        notices = notices or member("rpm", path, f"/{SHIPPED_NOTICES}")      # its notices, likewise
    wrong += archive_wrong(archive_header(asar), *app_expected())            # the app's archive
    text = notices.decode("utf-8", "replace") if notices is not None else ""  # the package's own notices
    wrong += archive_licences_wrong(archive_header(asar), app_expected()[1], text)  # each package's licence
    for line in wrong:                                                       # every difference
        print(f"inspect: DIFFERS: {line}")                                   # named
    print(f"inspect: {'FAILED' if wrong else 'passed'}: {len(expected())} files and links of the frozen folder "
          f"compared in each of {targets}; {'a feed build' if feed else 'no feed'}")  # the verdict
    return 1 if wrong else 0                                                 # gating


if __name__ == "__main__":                                                   # in the image only
    sys.exit(main(sys.argv[1:]))                                             # its exit code
