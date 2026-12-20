"""Made-up optional packages for the seam's checks. Each is written under a made-up name in the
test's own folder and put on the import path for that test only: the real layer's package is never planted, and the
seam is always given the made-up name (`launcher.LAYER_PACKAGE` patched for the test).

`WELL` is a package that behaves: `install(backend)` returns one object with `state`, `web` and `modules`, its
answers taken from its own `ANSWERS` (a session id → a mapping, None, or an exception to raise), its folder holding
one module and one sheet; `modules` lists that module and one address of another form (refused by the seam).
"""
from __future__ import annotations

import sys                                                                   # a planted module forgotten after its test
from pathlib import Path                                                     # the test's folder

from ade import launcher                                                     # the composition root, patched per test
from tests.fakes.app import fake_adapters                                    # a fake for every adapter

WELL = '''
from pathlib import Path
WEB = Path(__file__).resolve().parent / "web"
ANSWERS = {}
MODULES = ("../layer/mark.js", "./main.js")


class Made:
    web, modules = WEB, MODULES

    async def state(self, session_id, cwd):
        answer = ANSWERS.get(session_id)
        if isinstance(answer, Exception):
            raise answer
        return answer


def install(backend):
    return Made()
'''
WELL_FILES = {"web/mark.js": "export function mount() {}\n", "web/mark.css": ".mark { }\n"}  # its page files


def plant(root: Path, monkeypatch, name: str, source: str, files: "dict[str, str] | None" = None) -> Path:
    """Write the package `name` (its `__init__.py` is `source`, then `files` by relative path) under `root/planted`,
    put that folder first on the import path and forget any module of that name; the package's folder."""
    folder = root / "planted" / name                                         # the package
    folder.mkdir(parents=True)                                               # made here, by this test
    (folder / "__init__.py").write_text(source, encoding="utf-8")            # its code
    for rel, text in (files or {}).items():                                  # its other files
        (folder / rel).parent.mkdir(parents=True, exist_ok=True)             # their folders
        (folder / rel).write_text(text, encoding="utf-8")                    # each one
    monkeypatch.syspath_prepend(str(root / "planted"))                       # importable for this test only
    monkeypatch.delitem(sys.modules, name, raising=False)                    # a fresh import
    return folder                                                            # for the case


async def started(root: Path, monkeypatch, name: "str | None", entries: "list[dict]") -> launcher.Backend:
    """The real wiring over the fakes with the list `entries`, the seam given `name` (None: no package asked),
    started as `launcher.start` starts it: the settings, the seam, one read of the list."""
    monkeypatch.setattr(launcher, "LAYER_PACKAGE", name)                     # the made-up name, never the real one
    adapters = fake_adapters(root / "app")                                   # a fake for every adapter
    adapters.cli.entries = entries                                           # the list
    backend = launcher.build(adapters)                                       # nothing read yet
    await launcher.start(backend)                                            # the seam runs here
    return backend                                                           # for the case


def said(backend: launcher.Backend, kind: str) -> "list[dict]":
    """The fields of every log event of `kind`, in order."""
    return [fields for k, fields in backend.adapters.log.events if k == kind]  # the fake log keeps them


def layers(backend: launcher.Backend) -> "dict[str, object]":
    """Each pushed row's `layer`, by key."""
    return {row["key"]: row["layer"] for row in backend.hub.state()["rows"]}  # as the page receives them
