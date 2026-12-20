"""The packaging build's pins: `packaging/requirements.txt`, the one hashed file the build image
installs with `pip --require-hashes`, freezes the app with the versions it is tested with: every name it shares
with `constraints.txt` has the same version there, the app's three libraries are in it, and every line carries a
hash. Read from the files; nothing is installed or downloaded.
"""
import re                                                                    # the pins
from pathlib import Path                                                     # files

REPO = Path(__file__).resolve().parents[2]                                   # the repository's root
PIN = re.compile(r"^([A-Za-z0-9._-]+)==([A-Za-z0-9.]+)")                     # `name==version` at a line's start


def pins(text: str) -> "dict[str, str]":
    """`name==version` lines of a requirements or constraints text, by normalized name (PEP 503)."""
    found = {}                                                               # name → version
    for line in text.splitlines():                                           # each line
        match = PIN.match(line.strip())                                      # a pin, or a hash, a comment
        if match:                                                            # a pin
            found[re.sub(r"[-_.]+", "-", match.group(1)).lower()] = match.group(2)  # normalized
    return found                                                             # read by the checks


def disagreements(requirements: str, constraints: str) -> "dict[str, tuple[str, str]]":
    """The names both texts pin, with different versions: name → (requirements', constraints')."""
    ours, theirs = pins(requirements), pins(constraints)                     # both sides
    return {name: (ours[name], theirs[name]) for name in ours.keys() & theirs.keys() if ours[name] != theirs[name]}


def test_the_hashed_file_agrees_with_constraints():
    # Catches a frozen app built with other versions of its libraries than the tests ran on.
    requirements = (REPO / "packaging" / "requirements.txt").read_text(encoding="utf-8")  # the image's
    constraints = (REPO / "constraints.txt").read_text(encoding="utf-8")     # the checkout's
    assert disagreements(requirements, constraints) == {}                    # none
    found = pins(requirements)                                               # what the image installs
    assert (found["aiohttp"], found["watchfiles"], found["pygments"]) == ("3.14.5", "1.3.0", "2.21.0")  # written out
    assert found["pyinstaller"] == "6.22.3"                                  # the freezer, as requirements.in pins it


def test_a_disagreement_is_seen():
    # Catches a comparison that passes whatever the versions (the check above would then prove nothing).
    assert disagreements("aiohttp==3.14.4 \\\n    --hash=sha256:00\n", "aiohttp==3.14.5\n") == {
        "aiohttp": ("3.14.4", "3.14.5")}                                     # written out
    assert disagreements("Typing_Extensions==4.16.0\n", "typing-extensions==4.16.1\n") == {
        "typing-extensions": ("4.16.0", "4.16.1")}                           # names compared normalized


def test_every_pin_carries_a_sha256():
    # Catches a line pip would refuse under --require-hashes, found before an image build fails on it.
    lines = (REPO / "packaging" / "requirements.txt").read_text(encoding="utf-8").splitlines()  # as written
    pinned = [i for i, line in enumerate(lines) if PIN.match(line)]          # each pin's line
    assert len(pinned) >= 4                                                  # PyInstaller and the app's three at least
    for i in pinned:                                                         # the line after each pin
        assert lines[i].rstrip().endswith("\\"), lines[i]                    # continued
        assert re.fullmatch(r"\s+--hash=sha256:[0-9a-f]{64}", lines[i + 1]), lines[i + 1]  # one hash
