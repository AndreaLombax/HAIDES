"""`model.transcript.digest`: what a run of complete raw lines says, from the lines alone, so that a
worker thread can parse one piece of a large file while the loop merges the previous one. Every expected value is
written out here."""
import json                                                                  # made-up lines

from ade.model.transcript import Digest, digest                              # under test

PROMPT = {"type": "user", "message": {"role": "user", "content": "made-up prompt"}, "cwd": "/home/user/a"}
EDIT_A = {"type": "assistant", "cwd": "/home/user/a", "message": {"role": "assistant", "content": [
    {"type": "tool_use", "id": "t1", "name": "Edit", "input": {"file_path": "/home/user/a/x.py"}}]}}
EDIT_B = {"type": "assistant", "cwd": "/home/user/b", "message": {"role": "assistant", "content": [
    {"type": "tool_use", "id": "t2", "name": "Write", "input": {"file_path": "/home/user/a/y.py"}}]}}
PAGE = {"type": "frame-link", "frameUrl": "https://example.invalid/p", "title": "made-up page"}
COUNT = {"type": "frame-link", "artifactCount": 2}                           # most such lines carry only a count
MODE_1, MODE_2 = {"type": "permission-mode", "permissionMode": "auto"}, {"type": "permission-mode", "permissionMode": "plan"}


def raw(line: dict) -> bytes:
    """One complete line, without its end (as `split_complete_lines` hands it)."""
    return json.dumps(line).encode()                                         # JSON


def test_a_run_of_lines_gives_every_fact_in_order():
    # Catches: a fact of the one-pass read lost or reordered once the read is cut in pieces (the first edit's
    # place, the last mode, a page line, a folder), or a bad line ending the run.
    lines = [raw(EDIT_B), raw(PROMPT), b"{not json", raw(EDIT_A), raw(MODE_1), raw(EDIT_B), raw(PAGE), raw(COUNT),
             raw(MODE_2), b"[1, 2]"]                                         # two lines that are not objects
    found = digest(lines)
    assert (found.prompt, found.edited, found.links, found.mode, found.cwds) == (
        True, ("/home/user/a/y.py", "/home/user/a/x.py"), (PAGE,), "plan", ("/home/user/b", "/home/user/a"))
    assert found.problem is not None and found.problem.raw == b"{not json"   # the first bad line, kept raw


def test_an_empty_run_says_nothing():
    # Catches: a digest of no lines that invents a fact (a prompt, a mode) the merge would then keep.
    assert digest([]) == Digest(prompt=False, edited=(), links=(), mode=None, cwds=(), problem=None)
