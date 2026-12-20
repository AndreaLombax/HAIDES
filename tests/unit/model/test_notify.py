"""`model/notify`: which desktop notifications a poll gives, from the rows of the last
whole poll and of this one, compared by their words as `model.session.state_words` gives them. «needs you» for a
background row whose words are orange now and were not (or that was not listed); «finished» for one listed at both
polls whose words went from «working» to «your turn»; nothing at the first poll, for an interactive row, or for a row
that left the list; the setting lets through none, «needs you» only, or both. One table, each line a pair of polls;
every expected value is written out here, never produced by the code under test.
"""
import pytest                                                                # tables of cases

from ade.model import notify                                                 # under test
from ade.model.session import row_from_entry                                 # a row as the list gives it

NO = object()                                                                # a field left out of the entry
WORKING = {"state": "working", "status": "busy"}                             # «working»
APPROVAL = {"state": "blocked", "status": "waiting", "waitingFor": "permission prompt"}  # «needs approval»
QUESTION = {"state": "blocked", "status": "waiting", "waitingFor": "input needed"}  # «asks a question»
NEEDS_YOU = {"state": "blocked", "status": "idle"}                           # «needs you»
YOUR_TURN = {"state": "done", "status": "idle"}                              # «your turn»
STOPPED = {"state": "stopped", "pid": NO}                                    # «stopped», no process


def row(key: str = "0000000a", name=NO, cwd: str = "/home/user/project-1", **state):
    """A background row in the recorded shape (Claude Code 2.1.322) with the state given; `name` left out by default
    is written as `made-up <key>`."""
    entry = {"pid": 4242, "id": key, "cwd": cwd, "kind": "background", "startedAt": 1794508000000,
             "sessionId": f"00000000-0000-4000-8000-{key:0>12}", "name": f"made-up {key}" if name is NO else name,
             **state}                                                        # the fixture's field order
    return row_from_entry({k: v for k, v in entry.items() if v is not NO and v is not None})  # absent when left out


def interactive(**state):
    """An interactive row (another terminal): never acted on, never notified."""
    entry = {"pid": 5151, "cwd": "/home/user/project-2", "kind": "interactive", "startedAt": 1794508100000,
             "sessionId": "00000000-0000-4000-8000-0000000000b1", **state}   # what such an entry carries
    return row_from_entry(entry)                                             # as read


A, B = "0000000a", "0000000b"                                                # two background rows
CASES = [  # (rows of the last whole poll, or None; rows now; setting) → [(kind, key)]
    ("working → needs approval gives «needs you»",
     [row(A, **WORKING)], [row(A, **APPROVAL)], "all", [("needs", A)]),
    ("your turn → asks a question gives «needs you»",
     [row(A, **YOUR_TURN)], [row(A, **QUESTION)], "all", [("needs", A)]),
    ("a row first listed «needs you» gives it",
     [row(B, **WORKING)], [row(A, **NEEDS_YOU), row(B, **WORKING)], "all", [("needs", A)]),
    ("needs approval → needs approval gives nothing",
     [row(A, **APPROVAL)], [row(A, **APPROVAL)], "all", []),
    ("needs approval → asks a question gives nothing: orange before and now",
     [row(A, **APPROVAL)], [row(A, **QUESTION)], "all", []),
    ("working → your turn gives «finished»",
     [row(A, **WORKING)], [row(A, **YOUR_TURN)], "all", [("finished", A)]),
    ("working → needs approval gives «needs you» and no «finished»",
     [row(A, **WORKING)], [row(A, **APPROVAL)], "all", [("needs", A)]),
    ("your turn → your turn gives nothing",
     [row(A, **YOUR_TURN)], [row(A, **YOUR_TURN)], "all", []),
    ("stopped → your turn gives nothing: it was not working",
     [row(A, **STOPPED)], [row(A, **YOUR_TURN)], "all", []),
    ("a row first listed «your turn» gives nothing: it was not seen working",
     [], [row(A, **YOUR_TURN)], "all", []),
    ("an interactive row gives nothing",
     [interactive()], [interactive(), row(A, **WORKING)], "all", []),
    ("a row gone gives nothing",
     [row(A, **WORKING), row(B, **WORKING)], [row(B, **WORKING)], "all", []),
    ("no last poll gives nothing, an orange row included",
     None, [row(A, **APPROVAL), row(B, **YOUR_TURN)], "all", []),
    ("two rows, in the rows' order",
     [row(A, **WORKING), row(B, **WORKING)], [row(A, **YOUR_TURN), row(B, **QUESTION)], "all",
     [("finished", A), ("needs", B)]),
    ("off over a pair that gives both: nothing",
     [row(A, **WORKING), row(B, **WORKING)], [row(A, **APPROVAL), row(B, **YOUR_TURN)], "off", []),
    ("needs over the same pair: «needs you» only",
     [row(A, **WORKING), row(B, **WORKING)], [row(A, **APPROVAL), row(B, **YOUR_TURN)], "needs", [("needs", A)]),
    ("all over the same pair: both",
     [row(A, **WORKING), row(B, **WORKING)], [row(A, **APPROVAL), row(B, **YOUR_TURN)], "all",
     [("needs", A), ("finished", B)]),
]


@pytest.mark.parametrize("before, now, setting, expected", [case[1:] for case in CASES], ids=[c[0] for c in CASES])
def test_the_events_of_a_pair_of_polls(before, now, setting, expected):
    # Catches: a bubble for a row that stays orange (one per poll while it waits), none for a row that just turned
    # orange or finished, one at the first poll after a start (every waiting row at once), one for a row of another
    # terminal or a row gone, or the setting not honoured.
    last = None if before is None else notify.words_of(before)               # what the use case keeps
    assert [(kind, r.key) for kind, r in notify.changes(last, now, setting)] == expected


def test_words_of_keeps_each_rows_words_by_its_key():
    # Catches: a snapshot keyed by place (a new row on top would shift every comparison) or holding the rows' raw state.
    kept = notify.words_of([row(A, **WORKING), row(B, **APPROVAL)])          # two rows
    assert {key: (w.text, w.orange) for key, w in kept.items()} == {A: ("working", False), B: ("needs approval", True)}


def test_the_event_says_the_name_and_the_rows_second_line():
    # Catches: a notification that says nothing of which session, quotes its conversation, or names a row otherwise
    # than the list does (its name, else its folder's name).
    named = notify.event("1800000000000-1", "needs", row(A, **APPROVAL))     # a row with a name
    assert named == {"number": "1800000000000-1", "kind": "needs", "key": A, "title": "made-up 0000000a needs you",
                     "body": "project-1 · needs approval"}
    bare = notify.event("1800000000000-2", "finished", row(B, name=None, cwd="/home/user/billing", **YOUR_TURN))
    assert bare == {"number": "1800000000000-2", "kind": "finished", "key": B, "title": "billing finished",
                    "body": "billing · your turn"}


def test_a_number_is_the_first_instant_and_the_count():
    # Catches: a number reused across restarts of the app (a count alone restarts at 1, and a tag already shown
    # would replace the old bubble or be taken as shown).
    assert notify.number(1800000000000, 1) == "1800000000000-1"
    assert notify.number(1800000001000, 12) == "1800000001000-12"
