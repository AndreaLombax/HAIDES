"""The product's own data, read from its two files and never written: `name`, `maintainer` and `repository` of
`product.json` (the one place the product is named), `version` and `license` of `pyproject.toml`'s `[project]` (the
app's one version number, its licence). Read at each call, so a file changed is read again.

The files lie in `ROOT`, the folder `ade` lies in: the repository's root when run from source, the bundle's top folder
`_internal` when frozen (the frozen backend carries a copy of each beside its package). A file missing or unreadable,
a field missing or not text: `ProductFileError` naming the file and the field, never a value (the message is drawn in
the window). Standard library only.
"""
from __future__ import annotations

import json                                                                  # product.json
import tomllib                                                               # pyproject.toml
from dataclasses import dataclass                                            # the data read
from pathlib import Path                                                     # the files

ROOT = Path(__file__).resolve().parents[2]                                   # the folder `ade` lies in
_PRODUCT, _PYPROJECT = "product.json", "pyproject.toml"                      # the two files, by name


class ProductFileError(ValueError):
    """A product file that cannot be used: the message names the file and the field, never a value."""


@dataclass(frozen=True)
class ProductData:
    """What the two files say, each field as written."""
    name: str                                                                # product.json `name`
    maintainer: str                                                          # product.json `maintainer`
    repository: str                                                          # product.json `repository`
    version: str                                                             # pyproject.toml `[project] version`
    licence: str                                                             # pyproject.toml `[project] license`


class ProductFiles:
    """The two files under one root, read at each call."""

    def __init__(self, root: Path = ROOT):
        """`root`: the folder that holds `product.json` and `pyproject.toml`."""
        self._root = Path(root)                                              # where both lie

    def read(self) -> ProductData:
        """Both files read now; `ProductFileError` for a file or a field that cannot be used."""
        product = self._product()                                            # name, maintainer, repository
        project = self._project()                                            # version, licence
        return ProductData(name=product["name"], maintainer=product["maintainer"], repository=product["repository"],
                           version=project["version"], licence=project["license"])  # as written

    def _text(self, name: str) -> str:
        """A file's text; `ProductFileError` naming it when it is missing or cannot be read."""
        path = self._root / name                                             # beside the package
        try:
            return path.read_text(encoding="utf-8")                          # whole
        except FileNotFoundError:                                            # not there
            raise ProductFileError(f"{name}: no such file beside the package") from None
        except (OSError, UnicodeDecodeError):                                # a folder, no rights, not text
            raise ProductFileError(f"{name}: cannot be read") from None      # said without the system's words

    def _product(self) -> dict[str, str]:
        """`name`, `maintainer` and `repository` of product.json, each text."""
        try:
            data = json.loads(self._text(_PRODUCT))                           # the whole file
        except json.JSONDecodeError:                                         # not JSON
            raise ProductFileError(f"{_PRODUCT}: not valid JSON") from None   # said
        if not isinstance(data, dict):                                       # a list, a number
            raise ProductFileError(f"{_PRODUCT}: not a JSON object")          # said
        return {field: _field(_PRODUCT, f"the field {field}", data, field) for field in ("name", "maintainer",
                                                                                      "repository")}

    def _project(self) -> dict[str, str]:
        """`version` and `license` of pyproject.toml's `[project]`, each text."""
        try:
            data = tomllib.loads(self._text(_PYPROJECT))                      # the whole file
        except tomllib.TOMLDecodeError:                                      # not TOML
            raise ProductFileError(f"{_PYPROJECT}: not valid TOML") from None  # said
        project = data.get("project")                                        # the one table read
        project = project if isinstance(project, dict) else {}               # absent: every field missing
        return {field: _field(_PYPROJECT, f"[project] {field}", project, field) for field in ("version", "license")}


def _field(file: str, said: str, data: dict, key: str) -> str:
    """`data[key]` when it is text; else `ProductFileError` naming the file and the field (`said`), never the value."""
    if key not in data:                                                      # absent
        raise ProductFileError(f"{file}: {said} is missing")                 # by its name
    if not isinstance(data[key], str):                                       # a number, a table, null
        raise ProductFileError(f"{file}: {said} is not text")                # by its name, never its value
    return data[key]                                                         # as written
