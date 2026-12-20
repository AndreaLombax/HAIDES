"""`model/complete`: what the «another folder» field lists, as the person's shell completes a path, and what
its dim line offers, read by the shell's rule (`test_complete_shell.py` holds that rule's own table). Expected
values are written out here, never produced by the code under test.
"""
import pytest                                                                # tables of cases

from ade.model.complete import absolute, matching, typed_directory, typed_parts  # under test
from ade.model.used import UsedFolder                                        # a folder sessions run in
from tests.unit.model.test_complete_shell import decide                      # the rule over a made-up disk

HOME = "/home/user"                                                          # a made-up home


@pytest.mark.parametrize("typed, expected", [
    ("~", ("/home/user", "")),                                               # the home itself, every folder
    ("~/", ("/home/user", "")),                                              # the same, with its slash
    ("~/pro", ("/home/user", "pro")),                                        # the home, a prefix
    ("~/a/b/", ("/home/user/a/b", "")),                                      # a folder under it, all of it
    ("/srv/data/x", ("/srv/data", "x")),                                     # absolute: the parent, the last segment
    ("/srv/data/", ("/srv/data", "")),                                       # ends in `/`: that folder
    ("/", ("/", "")),                                                        # the root
    ("/sr", ("/", "sr")),                                                    # a prefix at the root
    ("~/.co", ("/home/user", ".co")),                                        # a hidden prefix, kept as typed
])
def test_typed_parts(typed, expected):
    # Catches: `~` not read against the home, a trailing slash read as a prefix, or the root lost.
    assert typed_parts(typed, HOME) == expected


@pytest.mark.parametrize("typed, expected", [
    ("projects", ("/home/user", "projects")),                                # a bare name: under the home
    ("./x", ("/home/user/.", "x")),                                          # relative: under the home, never normalised
    ("~other/x", ("/home/user/~other", "x")),                                # `~other` is a name, not another home
    ("", ("/home/user", "")),                                                # nothing: the home
])
def test_a_text_neither_absolute_nor_under_the_home_is_read_under_the_home(typed, expected):
    # Catches («nothing is refused for its form»): a relative text
    # read against the backend's own folder, or refused.
    assert typed_parts(typed, HOME) == expected


def test_absolute_reads_the_home_and_keeps_an_absolute_path_as_typed():
    # Catches: a start sent `~/x` (refused by `lifecycle.folder_path`), or a path normalised lexically
    # (`link/..` is not the link's parent: the start resolves it on disk).
    assert absolute("~", HOME) == "/home/user" and absolute("~/a/b", HOME) == "/home/user/a/b"
    assert absolute("~/a/", HOME) == "/home/user/a/" and absolute("/x/link/../y", HOME) == "/x/link/../y"
    assert absolute("bil", HOME) == "/home/user/bil"                         # a bare name: under the home


def test_matching_by_prefix_whatever_the_case_exact_case_first_hidden_after_a_dot_capped():
    # Catches: a prefix matched only in the exact case, the exact case not listed first, a hidden
    # folder offered unasked, an order that depends on case, a list longer than the cap, or the cut not counted.
    names = ["beta", "Alpha", ".config", "alpine", "Beta", ".cache", "gamma"]  # as the disk gives them
    assert matching(names, "", 50) == (["Alpha", "alpine", "Beta", "beta", "gamma"], 0)  # no hidden one
    assert matching(names, "al", 50) == (["alpine", "Alpha"], 0)             # the exact case first, then the other
    assert matching(names, "Al", 50) == (["Alpha", "alpine"], 0)             # the same, the other way round
    assert matching(names, "AL", 50) == (["Alpha", "alpine"], 0)             # neither exact: by name, case aside
    assert matching(names, ".", 50) == ([".cache", ".config"], 0)            # a dot asks for them
    assert matching(names, "", 2) == (["Alpha", "alpine"], 3)                # the cap; three more


def tab(text: str, names: list, directory: str = HOME) -> "str | None":
    """What Tab writes for `text` when `directory` holds `names` (no folder sessions run in)."""
    return decide(text, used=(), disk={directory: names})["completed"]      # the rule's answer


def test_completion_is_the_longest_common_beginning_and_one_name_goes_into_it():
    # Catches: Tab writing a relative name (start takes an absolute path), completing what adds nothing, or
    # stopping short of a single folder's own `/`.
    assert tab("/home/user/pro", ["project-1", "project-2"]) == "/home/user/project-"
    assert tab("/home/user/project-1", ["project-1"]) == "/home/user/project-1/"  # one: into it
    assert tab("/s", ["srv"], "/") == "/srv/"                                # at the root
    assert tab("/home/user/a", ["ab", "ac"]) is None                         # nothing to add
    assert tab("/home/user/x", []) is None                                   # nothing matches


def test_a_part_of_a_name_only_when_no_name_begins_with_it():
    # Catches: a middle part never accepted, accepted beside names that begin with it, matched in the exact case
    # only, or a hidden name reached through it.
    names = ["team-ledger-api", "old-ledger-tools", "Ledgers", "notes", ".ledger-cache"]  # made up
    assert matching(names, "ledger", 50) == (["Ledgers"], 0)                 # one begins with it: no middle part
    assert matching(names, "edge", 50) == (["Ledgers", "old-ledger-tools", "team-ledger-api"], 0)  # none begins
    assert matching(names, "EDGE", 50) == (["Ledgers", "old-ledger-tools", "team-ledger-api"], 0)  # case aside
    assert matching(names, "edge", 2) == (["Ledgers", "old-ledger-tools"], 1)  # capped too
    assert matching(names, "xyz", 50) == ([], 0)                             # nothing


def test_completion_is_written_in_the_names_own_spelling():
    # Catches: Tab writing the typed case instead of the names', completing what adds nothing, or rewriting a typed
    # part into a shorter beginning shared by names that only contain it.
    assert tab("/home/user/al", ["alpine", "Alpha"]) == "/home/user/alp"     # the first match's spelling
    assert tab("/home/user/AL", ["Alpha", "alpine"]) == "/home/user/Alp"
    assert tab("/home/user/notes", ["notes", "Notes"]) is None               # the same text: nothing added
    assert tab("/home/user/NOTES", ["Notes", "notes"]) == "/home/user/Notes"  # the names' spelling
    assert tab("/home/user/edge", ["old-ledger-tools", "team-ledger-api"]) is None  # nothing shared
    assert tab("/home/user/edge", ["ledger-a", "ledger-b"]) == "/home/user/ledger-"  # shared, longer
    assert tab("/home/user/edge", ["Ledgers"]) == "/home/user/Ledgers/"      # one: into it


KNOWN = (UsedFolder("/home/user/work/billing", "~/work/billing", 3, 3),
         UsedFolder("/home/user/work/shop-api", "~/work/shop-api", 2, 2),
         UsedFolder("/home/user/work/kiln", "~/work/kiln", 1, 1))            # in their order, most sessions first


def offered(text: str, names: list, known=KNOWN, directory: str = "/home/user/work") -> tuple:
    """(the dim line, grey, what → and Enter write) for `text` over `names` in `directory`."""
    got = decide(text, used=known, disk={directory: names} if names is not None else {})  # the rule's answer
    return got["said"], got["suggestion"], got["suggested"]                  # what the field shows and writes


def test_the_best_match_comes_first_from_the_folders_sessions_run_in():
    # Catches: the names offered before the folders
    # sessions run in, a less used folder before a more used one, the absolute form not read; and a whole
    # path that says a used folder under it instead of itself.
    assert offered("~/work/", ["billing", "docs"]) == ("~/work", None, None)  # a folder: Enter starts in it
    assert offered("~/work/s", ["shop-api", "sprout"]) == ("~/work/shop-api", "hop-api", "~/work/shop-api")
    assert offered("~/work/k", ["kiln", "kite"]) == ("~/work/kiln", "iln", "~/work/kiln")  # no `/`
    assert offered("/home/user/work/b", []) == ("/home/user/work/billing", "illing", "/home/user/work/billing")
    assert offered("~", ["ab"], directory=HOME) == ("~", None, None)          # the home itself: a folder


def test_else_the_first_entry_never_with_a_slash():
    # Catches (only Tab writes a last `/`): no match where
    # the shell would give one, a `/` written by → or Enter, or a name not listed first.
    assert offered("~/a", ["ab", "alpha"], directory=HOME) == ("~/ab", "b", "~/ab")  # the first entry
    assert offered("~/work/billing", ["billing"]) == ("~/work/billing", None, None)  # a folder: it starts
    assert offered("~/x/", ["one", "two"], (), "/home/user/x") == ("~/x", None, None)  # a folder: it starts
    assert offered("~", ["ab"], (), HOME) == ("~", None, None)                # `~` alone: the home


def test_grey_only_letter_for_letter():
    # Catches: grey that would rewrite a typed letter when taken (`B` → `billing`); → and End still write the best
    # match (they write what the dim line says, drawn grey or not).
    assert offered("~/work/B", ["billing"]) == ("~/work/billing", None, "~/work/billing")  # listed whatever the case
    assert offered("~/Work/", None) == ("~/Work/: no such folder", None, None)  # a used folder in another case: none
    assert offered("~/work/notes", ["Notes"], ()) == ("~/work/Notes", None, "~/work/Notes")  # a name in another case
    assert offered("~/work/z", []) == ("no folder matches", None, None)      # nothing at all


@pytest.mark.parametrize("typed, expected", [
    ("~", "~/"),                                                             # the home itself: its names follow `~/`
    ("~/", "~/"),                                                            # the same
    ("~/wo", "~/"),                                                          # a prefix under the home
    ("~/work/o", "~/work/"),                                                 # deeper, still under `~`
    ("~/a/b/", "~/a/b/"),                                                    # ends in `/`: that folder
    ("/home/user/wo", "/home/user/"),                                        # absolute stays absolute
    ("/", "/"), ("/sr", "/"),                                                # the root
])
def test_the_directory_as_typed_precedes_each_name_in_the_field(typed, expected):
    # Catches: a name walked or gone into written under the home's path where `~` was typed (the
    # person's shell keeps `~/`), or `~` written for an absolute text.
    assert typed_directory(typed) == expected


def test_a_completion_under_the_directory_as_typed_keeps_the_form():
    # Catches: Tab turning `~/pro` into `/home/user/project-`.
    assert tab("~/pro", ["project-1", "project-2"]) == "~/project-"
    assert tab("~/Pa", ["Papers"]) == "~/Papers/"                            # into it, under `~`
    assert tab("~", ["one"]) == "~/one/"                                     # `~` alone
    assert tab("/home/user/pro", ["project-1", "project-2"]) == "/home/user/project-"
