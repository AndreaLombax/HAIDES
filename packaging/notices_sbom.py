"""The crates compiled into a runtime package's wheel, read from the SBOMs the wheel carries
(`<name>-<version>.dist-info/sboms/*.cyclonedx.json`, CycloneDX): each component's name, version and the licence the
SBOM states, in any of CycloneDX's three forms (`licenses: [{expression}]`, `[{license: {id}}]`,
`[{license: {name}}]`); a component that states none is kept and said to state none, never dropped.

The SBOM lists the crates and their licences, not their texts: the texts are not in the wheel, and the notices do not
print them. `components(path)` reads one SBOM ([] for a file that is not a readable CycloneDX document, which the
notices' check then names); `files(dist)` lists a package's SBOMs by its RECORD; `entries(dist)` gives every component
of every SBOM of a package as a `Crate`. Standard library only; no network, no clock.
"""
import json                                                                  # the SBOMs
from pathlib import Path                                                     # files
from typing import NamedTuple                                                # one crate

NO_LICENCE = "no licence stated"                                             # a component whose SBOM states none


class Crate(NamedTuple):
    """One component of a package's SBOM: its name, version, the licence stated, and which wheel carries it."""
    name: str                                                                # as the SBOM names it
    version: str                                                             # as the SBOM gives it
    licence: str                                                             # as the SBOM states it, or `NO_LICENCE`
    note: str                                                                # the wheel and the SBOM it came from


def _licence(component: dict) -> str:
    """The licence a component states: its expressions, ids and names joined by `; ` in the SBOM's order; or
    `NO_LICENCE`."""
    stated = []                                                              # in the SBOM's order
    for item in component.get("licenses") or []:                             # each choice of the SBOM's
        named = item.get("license") or {}                                    # the id or name form
        value = item.get("expression") or named.get("id") or named.get("name")  # whichever form it uses
        if isinstance(value, str) and value.strip():                         # a real value
            stated.append(value.strip())                                     # as written
    return "; ".join(stated) or NO_LICENCE                                   # one value, or none said


def _walk(components: list) -> "list[dict]":
    """Every component of a CycloneDX list, the components each one nests included, in document order."""
    found = []                                                               # flat
    for component in components if isinstance(components, list) else []:    # the list as given
        if isinstance(component, dict):                                      # a component
            found += [component, *_walk(component.get("components") or [])]  # it, then what it nests
    return found                                                             # every one


def components(path: Path) -> "list[tuple[str, str, str]]":
    """(name, version, licence stated) of every component of the CycloneDX SBOM at `path`, in document order; [] for
    a file that is not JSON, not a CycloneDX document, or lists no component."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))            # the whole document
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):              # unreadable
        return []                                                            # nothing read: the check names it
    if not isinstance(data, dict) or data.get("bomFormat") != "CycloneDX":   # another kind of file
        return []                                                            # nothing read: the check names it
    return [(str(c.get("name", "")), str(c.get("version", "")), _licence(c)) for c in _walk(data.get("components"))]


def files(dist) -> "list[Path]":
    """The SBOMs of an installed package: the files its RECORD lists under its metadata folder's `sboms/`, sorted by
    name (none for a package with no RECORD or no SBOM)."""
    listed = [f for f in dist.files or [] if len(f.parts) == 3 and f.parts[0].endswith(".dist-info")
              and f.parts[1] == "sboms"]                                     # `<name>.dist-info/sboms/<file>`
    return sorted((Path(dist.locate_file(f)) for f in listed), key=lambda p: p.name)  # on disk, by name


def entries(dist) -> "list[Crate]":
    """Every component of every SBOM of an installed package, each noted with the wheel that carries it."""
    owner = f"{dist.metadata['Name']} {dist.version}"                        # e.g. `watchfiles 1.3.0`
    return [Crate(name, version, licence, f"compiled into {owner}'s wheel, listed in its {path.name}")
            for path in files(dist) for name, version, licence in components(path)]  # in the SBOMs' order
