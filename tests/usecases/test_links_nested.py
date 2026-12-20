"""`usecases/links`, the second reading: a plain relative path that is not there from the session's shown folder is
read once more inside each folder directly under it, and taken when EXACTLY ONE holds it (the person's case: the
session's folder holds the code repository one folder down, and the path was written from there). With none, two or
more, a dot folder, past 128 folders, or a found file the confinement refuses, everything is as before, in the same
words. The three verbs (`link`, `open-link`, `reveal-link`) read alike. Over the fakes; values written out here."""
import pytest                                                                # the refusals

from ade.model.view import pick_worktree                                     # a worktree Files shows
from ade.usecases.links import Links                                         # under test
from tests.fakes.browser import FakeBrowser                                  # opens nothing
from tests.fakes.file_manager import FakeFileManager                         # shows nothing, keeps the paths
from tests.usecases.test_links import Listed                                 # the rows of the last poll
from tests.usecases.tree_rig import ROOT, TreeRig, make_row, run             # a checkout in memory, a hub

ASKED = "Task/x.md"                                                          # the path as the screen wrote it
MISSING = {"would": None, "opened": f"^not opened: {ASKED}: No such file or directory$",
           "shown": f"^not shown: {ASKED}: No such file or directory$"}      # BASE's words for a missing path


class AskedFileManager(FakeFileManager):
    """The fake file manager, recording every path `exists` is asked about."""

    def __init__(self):
        """Nothing asked yet."""
        super().__init__()                                                   # the fake
        self.asked: list[str] = []                                           # each path, in order

    def exists(self, path):
        """Recorded, then answered by the fake."""
        self.asked.append(str(path))                                         # which path
        return super().exists(path)                                          # True only for `there`


def nested(*paths: str, cwd: str = ROOT) -> "tuple[TreeRig, object, Links, AskedFileManager]":
    """A checkout at ROOT holding `paths`, a row in `cwd` selected, `Links` over it: (rig, row, links, files)."""
    rig, row = TreeRig(), make_row(cwd=cwd)                                  # the checkout in memory
    for path in paths:                                                       # each file
        rig.fs.add_file(path, "a\n")                                         # on the fake disk
    rig.select(row)                                                          # its session selected
    files = AskedFileManager()                                               # keeps what it would show or check
    return rig, row, Links(rig.hub, Listed(row), rig.changes, FakeBrowser(), files), files


def refused_as_missing(links: Links, text: str = ASKED) -> None:
    """The three verbs answer `text` exactly as BASE answers a missing path."""
    assert run(links.would_open(text)) is None, text                         # no underline
    with pytest.raises(ValueError, match=MISSING["opened"]):                 # `open-link`'s words, to the letter
        run(links.open_clicked(text))
    with pytest.raises(ValueError, match=MISSING["shown"]):                  # `reveal-link`'s words, to the letter
        run(links.reveal_clicked(text))


@pytest.mark.parametrize("text", [ASKED, '"Task/x.md:12:3",', "./Task/x.md", "Task//x.md"])
def test_a_path_written_from_one_folder_down_is_found_by_the_three_verbs(text):
    # Catches: the person's path not underlined, not opened, or shown in the wrong folder; a `:line:col`, quotes, a
    # leading `./` or a doubled slash read apart from the plain path (D3, C7).
    rig, _row, links, files = nested("code/Task/x.md")                       # only one folder down
    assert run(links.would_open(text)) == {"kind": "file", "target": "code/Task/x.md"}
    assert run(links.open_clicked(text)) == {"opened": "file", "target": "code/Task/x.md", "problem": None}
    assert rig.hub.state()["view"]["file"] == "code/Task/x.md"               # the file pane shows it
    assert rig.hub.state()["panels"]["file"]["path"] == "code/Task/x.md"
    assert run(links.reveal_clicked(text)) == {"shown": "item", "target": "code/Task/x.md", "problem": None}
    assert files.revealed == [f"{ROOT}/code/Task/x.md"] and files.asked == []  # its absolute path, nothing else


def test_a_folder_written_from_one_folder_down_is_found_as_folders_are():
    # Catches: a folder one level down refused, or its trailing slash read apart (C7).
    _rig, _row, links, files = nested("code/Task/x.md")                      # `code/Task` is a folder
    assert run(links.would_open("Task/")) == {"kind": "file", "target": "code/Task"}
    assert run(links.reveal_clicked("Task/"))["target"] == "code/Task" and files.revealed == [f"{ROOT}/code/Task"]


def test_guard_the_first_reading_wins_and_no_look_is_made():
    # Guard (GREEN on BASE too). Catches: the folders looked in while the path is there from the session's folder.
    rig, _row, links, _files = nested("Task/x.md", "code/Task/x.md")         # both
    assert run(links.would_open(ASKED)) == {"kind": "file", "target": ASKED}
    assert run(links.open_clicked(ASKED))["target"] == ASKED and rig.fs.looked == []


def test_two_folders_holding_it_is_refused_in_the_words_of_a_missing_path():
    # Guard (GREEN on BASE too). Catches: a guess between two files (the narrow rule: exactly one), or a refusal in
    # new words.
    rig, _row, links, _files = nested("a/Task/x.md", "b/Task/x.md")          # two different files
    rig.fs.add_link("b-link", "b")                                           # a third name, one of the same two
    refused_as_missing(links)


def test_one_file_under_two_names_counts_once():
    # Catches: a folder and a link to it (`code`, `code-link`) refused as two holders (C6).
    rig, _row, links, _files = nested("code/Task/x.md")                      # one file
    rig.fs.add_link("code-link", "code")                                     # the same folder, another name
    assert run(links.would_open(ASKED)) == {"kind": "file", "target": "code/Task/x.md"}


def test_guard_no_folder_holds_it_as_before():
    # Guard (GREEN on BASE too). Catches: a missing path's words changed by the look.
    _rig, _row, links, _files = nested("code/Task/other.md")                 # a folder, not holding it
    refused_as_missing(links)


def test_a_missing_path_costs_one_look_of_the_shown_folder_per_answer():
    # Catches: a look per folder or below the shown folder, or more than one look per answer (D4).
    rig, _row, links, _files = nested("code/Task/other.md")                  # a folder, not holding it
    refused_as_missing(links)                                                # one answer per verb
    assert rig.fs.looked == [(ROOT, ASKED)] * 3                              # one look each, of the shown folder


@pytest.mark.parametrize("held", [".hidden/Task/x.md", "a/b/Task/x.md"])
def test_a_dot_folder_or_two_levels_down_is_not_looked_in(held):
    # Guard (GREEN on BASE too). Catches: a dot folder looked in, or a search below one level (D2: one level only).
    _rig, _row, links, _files = nested(held)                                 # held only there
    refused_as_missing(links)


@pytest.mark.parametrize("text", ["../x.md", f"{ROOT}/Task/x.md", "/home/user/elsewhere/x.md", "~/x.md",
                                  "README.md/x"])
def test_no_look_for_a_climb_an_absolute_path_the_home_form_or_a_file_asked_as_a_folder(text):
    # Guard (GREEN on BASE too). Catches: a second reading of a path that climbs, is absolute, is in the home's form
    # (D2), or is not missing but unreadable (`README.md/x`, C7); each would cost a look at every hover.
    rig, _row, links, _files = nested("README.md", "code/Task/x.md", "code/x.md", "code/README.md/x")  # decoys
    assert run(links.would_open(text)) is None, text                         # no underline, as BASE
    with pytest.raises(ValueError):                                          # refused, as BASE
        run(links.open_clicked(text))
    assert rig.fs.looked == [], rig.fs.looked                                # no look at all


def test_a_holder_that_leads_outside_gives_the_first_refusal_never_outside():
    # Guard (GREEN on BASE too). Catches: a copy of the home's reading that answers `outside` with a path the screen
    # never wrote, or asks the file manager about it (C3).
    rig, _row, links, files = nested("/home/user/elsewhere/Task/x.md")       # outside the checkout
    rig.fs.add_link("out", "/home/user/elsewhere")                           # one folder down, leading out
    files.there.update({f"{ROOT}/out/Task/x.md", "/home/user/elsewhere/Task/x.md"})  # «there», were it asked
    refused_as_missing(links)
    assert files.asked == [] and files.revealed == []                        # nothing asked, nothing shown


@pytest.mark.parametrize("count,found", [(128, True), (129, False)])
def test_past_128_folders_there_is_no_second_reading(count, found):
    # Catches: a look without bound (D2: at most 128 folders; past them, the first refusal).
    rig, _row, links, _files = nested("f000/Task/x.md")                      # the first folder holds it
    for i in range(1, count):                                                # the others, empty
        rig.fs.add_dir(f"f{i:03d}")                                          # one more folder
    answer = run(links.would_open(ASKED))                                    # one look
    assert answer == ({"kind": "file", "target": "f000/Task/x.md"} if found else None)
    assert len(rig.fs.looked) == 1                                           # looked once either way


def test_a_session_below_the_checkout_top_answers_relative_to_the_checkout():
    # Catches: a target relative to the session's folder, not the checkout's, so the pane would open another file
    # (K0-3 a).
    sub = f"{ROOT}/sub"                                                      # the session's folder
    rig, _row, links, files = nested("sub/code/Task/x.md", "other/Task/x.md", cwd=sub)  # ROOT's own is a decoy
    rig.git.roots[sub] = ROOT                                                # git's top is ROOT
    assert run(links.would_open(ASKED)) == {"kind": "file", "target": "sub/code/Task/x.md"}
    assert run(links.open_clicked(ASKED))["target"] == "sub/code/Task/x.md"
    assert rig.hub.state()["view"]["file"] == "sub/code/Task/x.md"           # the pane's file, checkout-relative
    assert run(links.reveal_clicked(ASKED))["target"] == "sub/code/Task/x.md"
    assert files.revealed == [f"{ROOT}/sub/code/Task/x.md"]


def test_a_picked_worktree_is_the_folder_looked_in():
    # Catches: the session's own folder looked in while Files shows another worktree (K0-3 b).
    worktree = "/home/user/project-1-wt"                                     # the pick's top, a checkout of its own
    rig, row, links, files = nested(f"{worktree}/code/Task/x.md", "other/Task/x.md")  # the own folder: a decoy
    rig.hub.apply(lambda view: pick_worktree(view, row.key, worktree))       # Files shows the worktree
    assert run(links.would_open(ASKED)) == {"kind": "file", "target": "code/Task/x.md"}
    assert run(links.reveal_clicked(ASKED))["target"] == "code/Task/x.md"
    assert files.revealed == [f"{worktree}/code/Task/x.md"] and rig.fs.looked[-1] == (worktree, ASKED)


def test_a_look_the_disk_refuses_gives_the_first_refusal():
    # Guard (GREEN on BASE too). Catches: an `OSError` of the look (the folder gone or unreadable) raised out of a
    # hover or a click (C1).
    _rig, _row, links, _files = nested("code/Task/x.md", cwd="/home/user/gone")  # the shown folder is not on disk
    refused_as_missing(links)
    rig, _row, links, _files = nested("code/Task/x.md")                      # there, but the look is refused

    async def refused(folder, path, most):
        """The system refuses the scan."""
        raise PermissionError(13, "Permission denied", folder)              # as `os.scandir` says it
    rig.fs.folders_holding = refused                                         # every look refused
    refused_as_missing(links)
