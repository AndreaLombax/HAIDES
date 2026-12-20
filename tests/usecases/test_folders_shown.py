"""The `folders` answer's field `shown`: the typed folder as the person reads it,
`~/…` under the home (`model.session.shown_path`, as `FolderPicker.pick` answers it), so that a folder the shell's own
dialog chose is written in the field in the same form as `pick-folder`'s. Over the fake disk; expected values are
written out here, never produced by the code under test.
"""
import asyncio                                                               # the use case is async

from ade.model.complete import answer, read_typed                            # the rule, pure
from ade.usecases.folders import folders_matching                            # under test
from tests.fakes.fs_reader import FakeFsReader                               # a disk in memory

HOME = "/home/user"                                                          # the made-up home


def ask(fs, typed: str, home: str = HOME) -> dict:
    """One answer of `folders`, as the command gets it."""
    return asyncio.run(folders_matching(fs, home, typed, ()))                # no used folder


def disk() -> FakeFsReader:
    """The home with one folder."""
    fs = FakeFsReader(HOME)                                                  # the home exists
    fs.add_dir("project-1")                                                  # a made-up folder
    return fs                                                                # the disk


def test_shown_is_the_home_as_tilde_in_each_spelling():
    # Catches: the home written back as its absolute path after the shell's dialog chose it.
    assert ask(disk(), "~")["shown"] == "~"                                  # typed as the mark
    assert ask(disk(), "/home/user")["shown"] == "~"                         # typed absolute
    assert ask(disk(), "/home/user/")["shown"] == "~"                        # a last slash names the same folder


def test_shown_is_tilde_slash_for_a_folder_under_the_home():
    # Catches: a chosen folder written absolute in the field where pick-folder writes `~/…`.
    assert ask(disk(), "/home/user/project-1")["shown"] == "~/project-1"     # absolute in, `~/…` out
    assert ask(disk(), "~/project-1/")["shown"] == "~/project-1"             # as typed, without its last slash


def test_shown_reads_the_home_through_its_link():
    # Catches: a dialog's answer through the resolved home (`/var/home/…` on this machine) not read as the home.
    fs = FakeFsReader("/var/home/user")                                      # the home, resolved
    fs.add_dir("a")                                                          # one folder
    fs.add_link("/home", "/var/home")                                        # `/home` is a link
    assert ask(fs, "/var/home/user/a", home="/home/user")["shown"] == "~/a"  # the dialog's form, read as the home's


def test_shown_is_the_path_itself_outside_the_home():
    # Catches: a folder outside the home turned into `~`, or a home that is a prefix of a longer name.
    assert ask(disk(), "/srv/data")["shown"] == "/srv/data"                  # outside: as written
    assert ask(disk(), "/home/username/x")["shown"] == "/home/username/x"    # `/home/user` is not its home


def test_shown_is_none_for_an_empty_text():
    # Catches: an empty field answered with a folder, which the page would write.
    assert ask(disk(), "")["shown"] is None                                  # nothing typed
    assert ask(disk(), "   ")["shown"] is None                               # spaces only


def test_the_pure_rule_answers_shown_against_the_home_it_was_given():
    # Catches: the field missing from the model's own answer (the use case adds only the home resolved on disk).
    typed = read_typed("/home/user/a/b", HOME)                               # read, pure
    assert answer(typed, (), None, None, 10)["shown"] == "~/a/b"             # `~/…`
    assert answer(read_typed("", HOME), (), None, None, 10)["shown"] is None  # empty: none
