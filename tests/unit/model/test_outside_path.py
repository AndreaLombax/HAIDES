"""`model.paths.outside_path`: a clicked path as the screen wrote it, made absolute without the disk (no link
followed), for a path the session's checkout does not hold. Expected values are written out here."""
import pytest                                                                # the cases

from ade.model.paths import outside_path                                     # under test

FOLDER, HOME = "/home/user/project", "/home/user"                            # the session's folder; the home


@pytest.mark.parametrize("path,expected", [
    ("notes/a.md", "/home/user/project/notes/a.md"),                         # relative: joined to the folder
    ("/etc/hosts", "/etc/hosts"),                                            # absolute: as written
    ("~/x.md", "/home/user/x.md"),                                           # `~/`: read from the home
    ("../sibling/x.md", "/home/user/sibling/x.md"),                          # `..` folded as text
    ("//etc/x", "/etc/x"),                                                   # a leading `//` folded to `/`
    ("/var/./tmp//x", "/var/tmp/x")])                                        # the rest normalised
def test_a_path_is_made_absolute_as_written(path, expected):
    """Would catch: a relative path read from the backend's own folder, `~` left as a name, `..` kept, or a URI
    built on `//` (`file:////etc/x`)."""
    assert outside_path(FOLDER, path, HOME) == expected


@pytest.mark.parametrize("path", ["/", "//", "/run", "/tmp", "../../..", "~/.."])
def test_the_root_and_what_lies_directly_under_it_are_never_a_path_to_show(path):
    """A lone slash is a separator on a terminal's screen and `/name` a slash command. Would catch: every `/` of
    Claude Code's screen underlined, and a click on it opening the root in the file manager."""
    assert outside_path(FOLDER, path, HOME) is None
