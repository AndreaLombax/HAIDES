"""`model/search.py` and the view's filter: every typed word in
any case, in one of a row's five fields or a hidden entry's three; no text, every row and no hidden entry; the text a
part of the view, never of the layout. The folders: offered for two or more, labelled, counted, ordered, six and the
rest; one folder's rows and history; two spellings of one folder one line; the line closed lets the folder go. Pure:
every expected value is written out here.
"""
from dataclasses import replace                                              # a row, labelled

import pytest                                                                # cases

from ade.model import search                                                 # under test
from ade.model.record import HIDDEN, Entry                                   # a hidden entry
from ade.model.session import row_from_entry                                 # what a read gives
from ade.model.view import View, from_layout, set_filter, set_only_folder, to_layout  # the view's text, folder

T = 1794508000000                                                            # a made-up start, milliseconds
A = row_from_entry({"id": "0000000a", "kind": "background", "cwd": "/home/user/garden", "startedAt": T,
                    "sessionId": "00000000-0000-4000-8000-00000000000a", "name": "made-up Parser", "state": "working",
                    "pid": 1})                                               # working, in garden
B = replace(row_from_entry({"id": "0000000b", "kind": "background", "cwd": "/home/user/kitchen", "startedAt": T + 1,
                            "sessionId": "00000000-0000-4000-8000-00000000000b", "name": "made-up other",
                            "state": "done"}),
            label="Soup", layer={"search": "dinner", "other": "supper"})     # labelled; a layer's word, another key
H = Entry("00000000-0000-4000-8000-0000000000c1", None, None, "interactive", "made-up gone", "Tomatoes",
          "/home/user/garden", 1, 2.0, HIDDEN, 3.0)                          # hidden, labelled


@pytest.mark.parametrize("text, keys", [
    (None, ["0000000a", "0000000b"]), ("", ["0000000a", "0000000b"]), ("   ", ["0000000a", "0000000b"]),
    ("parser", ["0000000a"]), ("PARSER", ["0000000a"]),                       # Claude Code's name, any case
    ("soup", ["0000000b"]), ("kitchen", ["0000000b"]), ("dinner", ["0000000b"]),  # the label, the folder, the layer's
    ("supper", []),                                                          # word; another key of its answer, never
    ("working", ["0000000a"]), ("turn", ["0000000b"]),                       # the state words
    ("garden working", ["0000000a"]), ("garden turn", []), ("made-up", ["0000000a", "0000000b"]),  # every word
    ("parsergarden", [])])                                                   # a word never spans two fields
def test_a_row_matches_when_every_word_stands_in_one_of_its_five_fields(text, keys):
    # Catches: a word matched in one field only (the label, or the name), any word instead of every word, a case
    # that hides a row, or a word that matches across two fields.
    assert [r.key for r in search.matching_rows([A, B], text)] == keys


@pytest.mark.parametrize("text, found", [(None, 0), ("", 0), ("tomatoes", 1), ("garden", 1), ("gone", 1),
                                        ("garden soup", 0)])
def test_a_hidden_entry_matches_by_its_label_name_and_folder_and_never_under_no_word(text, found):
    # Catches: the whole history listed under an empty line, or a hidden entry not found by its label.
    assert len(search.matching_entries([H], text)) == found


def test_the_count_and_the_view_s_text_which_never_reaches_the_layout():
    # Catches: the filter kept across a restart of the app (it is never kept), or a text of any
    # length accepted.
    assert search.count_words(3, 12) == "3 of 12"
    view = set_filter(View(), "garden")                                      # typed
    assert view.filter == "garden" and set_filter(view, None).filter is None and set_filter(view, "").filter == ""
    assert "filter" not in to_layout(view) and from_layout(to_layout(view)).filter is None
    with pytest.raises(ValueError, match="filter: at most 200 characters, not 201"):
        set_filter(View(), "x" * 201)



def _row(key: str, cwd: str):
    """A made-up row of `key` in `cwd`."""
    return row_from_entry({"id": key, "kind": "background", "cwd": cwd, "startedAt": T + int(key, 16),
                           "sessionId": f"00000000-0000-4000-8000-0000{key}", "name": "made-up", "state": "done"})


def _home(cwd: str) -> str:
    """The shown form of a made-up machine where `/var/home/user` and `/home/user` are one home."""
    for home in ("/var/home/user", "/home/user"):                            # either spelling
        if cwd == home or cwd.startswith(home + "/"):                        # under the home
            return "~" + cwd[len(home):]                                     # as the person reads it
    return cwd                                                               # as written


def _offer(cwds, shown=_home):
    """The offer of one row a `cwd`, as `(label, sessions)` pairs, and the number beyond six."""
    folders, more = search.folder_offer([_row(f"{i:08x}", c) for i, c in enumerate(cwds, 1)], shown)
    return [(f.label, f.sessions) for f in folders], more


def test_the_offer_needs_two_folders_counts_and_orders_them():
    # Catches: an offer for one folder, a count of folders not rows, an order by path or by case.
    assert _offer(["/home/user/garden", "/home/user/garden"]) == ([], 0)    # one folder: nothing
    assert _offer(["/home/user/b", "/home/user/garden", "/home/user/B", "/home/user/garden", "/home/user/a"]) == (
        [("garden", 2), ("a", 1), ("B", 1), ("b", 1)], 0)                    # most first; folded, then as written


def test_six_folders_at_most_and_the_number_of_the_others():
    # Catches: a seventh line, the rest uncounted.
    folders, more = _offer([f"/home/user/f{i}" for i in range(9)])
    assert [label for label, _ in folders] == ["f0", "f1", "f2", "f3", "f4", "f5"] and more == 3


def test_one_name_twice_takes_its_parent_and_the_same_parent_twice_the_whole_path():
    # Catches: two `api` lines nobody can tell apart; a label that is a path for every folder.
    assert _offer(["/home/user/work/api", "/home/user/play/api", "/home/user/garden"]) == (
        [("garden", 1), ("play/api", 1), ("work/api", 1)], 0)
    assert _offer(["/home/user/a/work/api", "/home/user/b/work/api", "/home/user/play/api"]) == (
        [("play/api", 1), ("~/a/work/api", 1), ("~/b/work/api", 1)], 0)      # the same name and parent: whole


def test_two_spellings_of_one_folder_are_one_line_with_the_first_rows_path():
    # Catches: `/home/…` and `/var/home/…` drawn as two folders.
    rows = [_row("0000000a", "/var/home/user/garden"), _row("0000000b", "/home/user/garden"),
            _row("0000000c", "/home/user/kitchen")]
    folders, more = search.folder_offer(rows, _home)
    assert [(f.shown, f.path, f.label, f.sessions) for f in folders] == [
        ("~/garden", "/var/home/user/garden", "garden", 2), ("~/kitchen", "/home/user/kitchen", "kitchen", 1)]
    assert [r.key for r in search.in_folder(rows, "~/garden", _home)] == ["0000000a", "0000000b"] and more == 0


@pytest.mark.parametrize("name", ["made up", "made·up", "made…up", "made\"up", "café crème"])
def test_a_name_with_a_space_a_dot_an_ellipsis_or_a_quote_is_its_own_label(name):
    # Catches: a label split, cut or escaped by the rule (the page draws it as text).
    labels = sorted([("garden", 1), (name, 1)], key=lambda pair: (pair[0].casefold(), pair[0]))  # by label
    assert _offer([f"/home/user/{name}", "/home/user/garden"]) == (labels, 0)


def test_one_folder_s_history_and_its_label_when_no_row_runs_there():
    # Catches: another folder's hidden entries in the line; no label for a folder left with no row.
    other = replace(H, session_id="00000000-0000-4000-8000-0000000000c2", cwd="/home/user/kitchen")
    assert search.entries_in_folder([H, other], "~/garden", _home) == (H,)
    assert search.matching_entries(search.entries_in_folder([H, other], "~/garden", _home), "tomatoes") == (H,)
    assert search.folder_label([A, B], "~/garden", _home) == "garden"        # among the rows, as offered
    assert search.folder_label([B], "~/gone/far", _home) == "far"           # no row: its name


def test_a_folder_opens_the_line_and_closing_the_line_lets_it_go():
    # Catches: a folder chosen with the line closed (nothing drawn), the words dropped when it is let go.
    view = set_only_folder(View(), "~/garden")                               # from a closed line
    assert (view.filter, view.only_folder) == ("", "~/garden")
    typed = set_only_folder(set_filter(view, "made"), None)                  # let go, the words kept
    assert (typed.filter, typed.only_folder) == ("made", None)
    assert set_filter(set_filter(view, "made"), None).only_folder is None   # closed: all of it goes
    assert "only_folder" not in to_layout(view) and from_layout(to_layout(view)).only_folder is None


def test_the_folders_beyond_the_six_in_order_and_at_most_sixty():
    # Catches: the rest drawn from the six, out of the offer's order, unbounded, or offered for one folder.
    cwds = [f"/home/user/made-up-{n:02d}" for n in range(70)]                # seventy folders, one row each
    rows = [_row(f"{i:08x}", c) for i, c in enumerate(cwds, 1)]              # in the list's order
    rest = search.folder_rest(rows, _home)                                   # beyond the six
    assert len(rest) == search.REST_SHOWN == 60 and rest[0].label == "made-up-06" and rest[-1].label == "made-up-65"
    assert search.folder_rest(rows[:8], _home)[1].label == "made-up-07" and search.folder_rest(rows[:6], _home) == ()
    assert search.folder_rest(rows[:1] * 3, _home) == ()                     # one folder: nothing at all
