"""`model.paths.nested_path` and `model.paths.one_holder`: whether a clicked path that is not there from the session's
shown folder is read once more inside each folder directly under it, with which text, and which folder, if any, holds
it. Pure; expected values are written out here."""
import pytest                                                                # the cases

from ade.model.paths import NESTED_MOST, nested_path, one_holder              # under test


@pytest.mark.parametrize("path,expected", [
    ("Task/x.md", "Task/x.md"),                                              # a plain relative path, as written
    ("./Task/x.md", "Task/x.md"),                                            # a leading `./` folded
    ("Task//x.md", "Task/x.md"),                                             # a doubled slash folded
    ("Task/", "Task"),                                                       # a trailing slash: the folder's name
    ("a/../Task/x.md", "Task/x.md"),                                         # `a/..` folded as text
    ("x.md", "x.md")])                                                       # a bare name
def test_a_plain_relative_path_is_read_again_folded(path, expected):
    # Catches: a shape C7 names (`./`, `//`, a trailing slash) left out of the second reading, or the text joined as
    # written instead of folded.
    assert nested_path(path) == expected


@pytest.mark.parametrize("path", ["", "/etc/x.md", "~/x.md", "~", "~user/x.md", "../x.md", "..", "a/../../x.md",
                                  ".", "./", "..x/y.md"])
def test_no_second_reading_for_absolute_home_climbing_or_the_folder_itself(path):
    # Catches: an absolute path, the home's form or a path that climbs out read one folder down (D2), or the folder
    # itself taken for a file. `..x/y.md` starts with `..`: read once only (C7, as written).
    assert nested_path(path) is None


def test_exactly_one_file_gives_its_folder_and_two_names_of_one_file_count_once():
    # Catches: two folders that are the same folder (`code` and a link `code-link` to it) refused as two holders
    # (C6), the later name used, or two different files taken.
    assert one_holder([("code", "/r/code/Task/x.md")]) == "code"
    assert one_holder([("code-link", "/r/code/Task/x.md"), ("code", "/r/code/Task/x.md")]) == "code"
    assert one_holder([("a", "/r/a/Task/x.md"), ("b", "/r/b/Task/x.md")]) is None
    assert one_holder([]) is None


def test_the_cap_is_written_out():
    # Catches: the bound of the look moved without the brief (D2: 128 folders).
    assert NESTED_MOST == 128
