"""The recorded fixtures hold made-up values only: no tool call, message or request id of a real session (each is
`<prefix>_madeup<digits>`, keys included), and no real file's name in a project's path (each file under
`/home/user/project-<n>/` that ends in `.md` or `.py` has a base name that starts with `made-up-`). The id pattern is
the rewriter's own, copied here: the rewriter is not part of the public tree.
"""
import re                                                                    # the two patterns
from pathlib import Path                                                     # the fixtures

REPO = Path(__file__).resolve().parents[2]                                   # the repository's root
FIXTURES = REPO / "tests" / "fixtures"                                       # the recorded files
API_ID = re.compile(r"\b(toolu|srvtoolu|msg|req)_[A-Za-z0-9]{8,}\b")         # tool-use, message and request ids
MADE_UP_ID = re.compile(r"(toolu|srvtoolu|msg|req)_madeup\d+")               # the form the rewriter gives them
PROJECT_FILE = re.compile(r"/home/user/project-\d+/[^\"\s]*\.(?:md|py)\b")   # a file under a made-up project root


def fixture_texts() -> "list[tuple[str, str]]":
    """(name, text) of every fixture file, read as text."""
    return [(path.relative_to(FIXTURES).as_posix(), path.read_text(encoding="utf-8", errors="replace"))
            for path in sorted(FIXTURES.rglob("*")) if path.is_file()]       # every file, in order


def test_no_real_looking_id_stands_in_the_fixtures():
    # Catches: a real tool call's id kept in a fixture, as a value or as a dictionary's key (`wireToolInputs`).
    found = [f"{name}:{text.count(chr(10), 0, m.start()) + 1}: {m.group(0)}" for name, text in fixture_texts()
             for m in API_ID.finditer(text) if not MADE_UP_ID.fullmatch(m.group(0))]  # every other id, placed
    assert found == [], found                                                # none
    assert not API_ID.search("toolu_made_up_0001")                           # the connector fixture's id: too short


def test_every_project_file_named_in_the_fixtures_is_made_up():
    # Catches: the name of a real file of the recording machine kept in a path's tail.
    found = [f"{name}: {m.group(0)}" for name, text in fixture_texts() if name.endswith(".json")
             for m in PROJECT_FILE.finditer(text) if not m.group(0).rsplit("/", 1)[-1].startswith("made-up-")]
    assert found == [], found                                                # none
