"""The crates compiled into a wheel: `packaging/notices_sbom.py` reads each runtime package's
`*.dist-info/sboms/*.cyclonedx.json` and the notices list every component it names, with the licence the SBOM states
(an expression, a licence id, a licence name, or none); a runtime package whose SBOM gives no entry fails the check
by its name. Made-up packages and SBOMs in `tmp_path`, except the check that reads watchfiles' own SBOM.
"""
import importlib.metadata                                                    # the installed watchfiles
import importlib.util                                                        # packaging/notices.py, by its path
import json                                                                  # the SBOMs
import sys                                                                   # the module registered before it runs
from pathlib import Path                                                     # files

REPO = Path(__file__).resolve().parents[2]                                   # the repository's root
SPEC = importlib.util.spec_from_file_location("haides_notices_for_sbom", REPO / "packaging" / "notices.py")
notices = importlib.util.module_from_spec(SPEC)                              # loaded once
sys.modules[SPEC.name] = notices                                             # named, as a module run by path is
SPEC.loader.exec_module(notices)                                             # its functions defined
sbom = notices.sources.sbom                                                  # the SBOM reader, as the notices load it
MADE_UP = {"bomFormat": "CycloneDX", "specVersion": "1.5", "components": [  # one component of each kind
    {"type": "library", "name": "made-up-expression", "version": "1.0.0", "licenses": [{"expression": "MIT OR Apache-2.0"}]},
    {"type": "library", "name": "made-up-id", "version": "2.0.0", "licenses": [{"license": {"id": "MIT"}}]},
    {"type": "library", "name": "made-up-name", "version": "3.0.0", "licenses": [{"license": {"name": "Made-Up Licence"}}]},
    {"type": "library", "name": "made-up-none", "version": "4.0.0"}]}       # no licence stated


def every_component(data: dict) -> "list[dict]":
    """Every component of a CycloneDX document, nested ones included: the check's own walk."""
    found = []                                                               # in document order
    for component in data.get("components", []):                             # the top level
        found += [component, *every_component(component)]                    # and what it nests
    return found                                                             # all of them


def plant(site: Path, name: str, document: "dict | str") -> None:
    """A made-up installed package under `site` with one licence file and one SBOM, both listed in its RECORD."""
    info = site / f"{name.replace('-', '_')}-1.0.dist-info"                  # the folder pip makes
    (info / "licenses").mkdir(parents=True)                                  # its licences' folder
    (info / "sboms").mkdir()                                                 # its SBOMs' folder
    (info / "licenses" / "LICENSE").write_text("made-up licence text\n", encoding="utf-8")  # its text
    text = document if isinstance(document, str) else json.dumps(document)   # as given, or written as JSON
    (info / "sboms" / "made_up.cyclonedx.json").write_text(text, encoding="utf-8")  # its SBOM
    (info / "METADATA").write_text(f"Metadata-Version: 2.4\nName: {name}\nVersion: 1.0\nLicense-Expression: MIT\n"
                                   "License-File: LICENSE\n", encoding="utf-8")  # the metadata
    (info / "RECORD").write_text("".join(f"{info.name}/{rel},,\n" for rel in (  # the files the package installed
        "METADATA", "RECORD", "licenses/LICENSE", "sboms/made_up.cyclonedx.json")), encoding="utf-8")


def test_the_crates_group_holds_every_component_of_watchfiles_sbom():
    # Catches: the Rust crates compiled into watchfiles' wheel left out of the notices, or some of them dropped.
    dist = importlib.metadata.distribution("watchfiles")                     # as installed
    files = sbom.files(dist)                                                 # its SBOMs
    assert len(files) == 1 and files[0].name == "watchfiles_rust_notify.cyclonedx.json", files
    wanted = every_component(json.loads(files[0].read_text(encoding="utf-8")))  # the check's own read
    crates = [e for e in notices.sources.gather() if e.group == "crates"]    # the group, as generated
    assert sorted((e.name, e.version) for e in crates) == sorted((c["name"], c["version"]) for c in wanted)
    assert len(crates) == len(wanted) > 0                                    # the count read from the SBOM
    out = (REPO / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")      # the generated file
    assert all(f"| {e.name} | {e.version} |" in out for e in crates)         # each printed


def test_each_form_of_a_stated_licence_is_read_and_none_is_kept(tmp_path):
    # Catches: a component dropped because its licence is written in another of CycloneDX's forms, or has none.
    path = tmp_path / "made_up.cyclonedx.json"                               # a made-up SBOM
    path.write_text(json.dumps(MADE_UP), encoding="utf-8")                   # four components
    assert sbom.components(path) == [("made-up-expression", "1.0.0", "MIT OR Apache-2.0"),
                                     ("made-up-id", "2.0.0", "MIT"), ("made-up-name", "3.0.0", "Made-Up Licence"),
                                     ("made-up-none", "4.0.0", "no licence stated")]


def test_the_crates_of_a_package_are_printed_with_the_licence_stated(tmp_path):
    # Catches: a runtime package's SBOM read but its components not printed, or printed with another licence.
    plant(tmp_path, "made-up", MADE_UP)                                      # a package with an SBOM
    requirements = tmp_path / "requirements.txt"                             # its pin
    requirements.write_text("made-up==1.0\n", encoding="utf-8")              # one package
    out = notices.render(notices.sources.gather(site=tmp_path, requirements=requirements))  # generated
    for component in MADE_UP["components"]:                                  # each of the four
        assert f"| {component['name']} | {component['version']} |" in out, component["name"]
    assert "| made-up-none | 4.0.0 | no licence stated |" in out             # kept, and said


def test_a_package_whose_sbom_gives_no_entry_fails_the_check_by_name(tmp_path):
    # Catches: a runtime package whose crates the notices cannot list (an empty or unreadable SBOM) passed in silence.
    plant(tmp_path, "made-up", {"bomFormat": "CycloneDX", "specVersion": "1.5", "components": []})  # nothing listed
    plant(tmp_path, "made-up-two", "not JSON")                               # unreadable
    requirements = tmp_path / "requirements.txt"                             # their pins
    requirements.write_text("made-up==1.0\nmade-up-two==1.0\n", encoding="utf-8")  # two packages
    found = notices.check(site=tmp_path, requirements=requirements)          # the problems
    for name in ("made-up", "made-up-two"):                                  # each package
        assert [p for p in found if p.startswith(f"{name}: ") and "made_up.cyclonedx.json" in p], (name, found)
