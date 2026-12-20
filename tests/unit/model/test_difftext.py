"""`model/difftext`: one file's lines, numbered on both sides, and the caps.

Every diff literal below is what git 2.54.0 printed for `git diff HEAD -- <path>` in a throwaway repository
(made-up files); the tests run no git.
"""
import pytest                                                                # tables of cases

from ade.model.difftext import Line, cap_lines, parse_diff, untracked_as_added  # under test

TRACKED = (b"diff --git a/keep.txt b/keep.txt\nindex 4cb29ea..6addb9b 100644\n--- a/keep.txt\n+++ b/keep.txt\n"
           b"@@ -1,3 +1,4 @@\n one\n-two\n+TWO\n three\n+four\n")            # a line changed, one added
DELETED = (b"diff --git a/gone.txt b/gone.txt\ndeleted file mode 100644\nindex a85183a..0000000\n--- a/gone.txt\n"
           b"+++ /dev/null\n@@ -1,2 +0,0 @@\n-gone 1\n-gone 2\n")              # a deleted file
ADDED = (b"diff --git a/new name.txt b/new name.txt\nnew file mode 100644\nindex 0000000..9405325\n--- /dev/null\n"
         b"+++ b/new name.txt\t\n@@ -0,0 +1,5 @@\n+a\n+b\n+c\n+d\n+e\n")      # a new file, a space in its name
BINARY = (b"diff --git a/blob.bin b/blob.bin\nindex 6772730..d57cc44 100644\n"
          b"Binary files a/blob.bin and b/blob.bin differ\n")                # no hunk
SHORT = (b"diff --git a/mod.txt b/mod.txt\nindex 587be6b..04ec35a 100644\n--- a/mod.txt\n+++ b/mod.txt\n"
         b"@@ -1 +1,3 @@\n x\n+y\n+z\n")                                     # `-1` alone: one line
NO_NEWLINE = (b"diff --git a/nonl.txt b/nonl.txt\nnew file mode 100644\nindex 0000000..3dab7f7\n--- /dev/null\n"
              b"+++ b/nonl.txt\n@@ -0,0 +1,2 @@\n+l1\n+l2\n\\ No newline at end of file\n")
DASHES = (b"diff --git a/sql.txt b/sql.txt\nindex 6fc90f3..ab290eb 100644\n--- a/sql.txt\n+++ b/sql.txt\n"
          b"@@ -1,2 +1 @@\n--- a comment\n select 1;\n")                     # a removed line `-- a comment`
CRLF = (b"diff --git a/crlf.txt b/crlf.txt\nindex c30dea8..57213eb 100644\n--- a/crlf.txt\n+++ b/crlf.txt\n"
        b"@@ -1,2 +1,2 @@\n a\r\n-b\r\n+B\r\n")                               # Windows line ends
EMPTIED = (b"diff --git a/one.txt b/one.txt\nindex 6c542ab..e69de29 100644\n--- a/one.txt\n+++ b/one.txt\n"
           b"@@ -1 +0,0 @@\n-only\n")                                         # `-1` alone, nothing left after
MID_NOTE = (b"diff --git a/tail.txt b/tail.txt\nindex 0a207c0..0f7bc76 100644\n--- a/tail.txt\n+++ b/tail.txt\n"
            b"@@ -1,2 +1,2 @@\n a\n-b\n\\ No newline at end of file\n+c\n")  # the note inside the hunk
HUNKS = (b"diff --git a/two.txt b/two.txt\nindex c4352f8..5964bfd 100644\n--- a/two.txt\n+++ b/two.txt\n"
         b"@@ -1,5 +1,5 @@\n line 1\n-line 2\n+LINE 2\n line 3\n line 4\n line 5\n"
         b"@@ -8,6 +8,7 @@ line 7\n line 8\n line 9\n line 10\n+inserted\n line 11\n line 12\n line 13\n"
         b"@@ -15,6 +16,6 @@ line 14\n line 15\n line 16\n line 17\n-line 18\n+LINE 18\n line 19\n line 20\n")


def test_tracked_file_lines_with_both_numbers():
    """Context, removed and added lines, each numbered on its side(s)."""
    # Catches: a line numbered on the wrong side, a removed line dropped, or a marker left in the text.
    assert parse_diff(TRACKED) == (Line(" ", 1, 1, "one"), Line("-", 2, None, "two"), Line("+", None, 2, "TWO"),
                                   Line(" ", 3, 3, "three"), Line("+", None, 4, "four"))


def test_deleted_file_is_every_line_removed():
    """A deleted file is a file whose every line is removed."""
    assert parse_diff(DELETED) == (Line("-", 1, None, "gone 1"), Line("-", 2, None, "gone 2"))


def test_untracked_file_is_every_line_added():
    """An untracked file: git prints nothing for it; every line of the file is added, numbered from 1."""
    # Catches: an untracked file shown empty, or its last line lost when it has no line end.
    assert untracked_as_added("u1\nu2") == (Line("+", None, 1, "u1"), Line("+", None, 2, "u2"))  # as recorded
    assert untracked_as_added("a\r\n\nb\n") == (Line("+", None, 1, "a"), Line("+", None, 2, ""),
                                                Line("+", None, 3, "b"))     # CRLF, an empty line, a final end
    assert untracked_as_added("") == () and untracked_as_added("\n") == (Line("+", None, 1, ""),)


def test_other_recorded_shapes():
    """A new file, a binary file, `-1` without a count, `\\ No newline`, a removed `--` line, CRLF ends."""
    assert parse_diff(ADDED) == tuple(Line("+", None, n, t) for n, t in enumerate("abcde", 1))  # all added
    assert parse_diff(BINARY) == ()                                          # named by its status, not drawn
    assert parse_diff(SHORT) == (Line(" ", 1, 1, "x"), Line("+", None, 2, "y"), Line("+", None, 3, "z"))
    assert parse_diff(NO_NEWLINE) == (Line("+", None, 1, "l1"), Line("+", None, 2, "l2"))  # the note is no line
    assert parse_diff(DASHES) == (Line("-", 1, None, "-- a comment"), Line(" ", 2, 1, "select 1;"))  # not a header
    assert parse_diff(CRLF) == (Line(" ", 1, 1, "a"), Line("-", 2, None, "b"), Line("+", None, 2, "B"))
    assert parse_diff(b"") == ()                                             # an unchanged file
    assert parse_diff(EMPTIED) == (Line("-", 1, None, "only"),)              # `-1` counts one line
    assert parse_diff(MID_NOTE) == (Line(" ", 1, 1, "a"), Line("-", 2, None, "b"), Line("+", None, 2, "c"))


def test_several_hunks_restart_their_numbers():
    """Each hunk numbers from its own header; lines between hunks are not invented."""
    lines = parse_diff(HUNKS)                                                # three hunks
    assert [(l.kind, l.old, l.new) for l in lines if l.kind != " "] == [
        ("-", 2, None), ("+", None, 2), ("+", None, 11), ("-", 18, None), ("+", None, 19)]  # where each change is
    assert (lines[6], lines[-1]) == (Line(" ", 8, 8, "line 8"), Line(" ", 20, 21, "line 20"))  # hunk starts, end
    assert len(lines) == 20                                                  # 6 + 7 + 7 lines, nothing more


def test_bad_line_inside_a_hunk_raises():
    """A line with no marker inside a hunk is a changed shape, said."""
    with pytest.raises(ValueError):                                          # never skipped
        parse_diff(b"@@ -1,2 +1,2 @@\n a\n*b\n")                             # `*` is no marker
    assert parse_diff(b"@@ -1,2 +1,2 @@\n a\n\n") == (Line(" ", 1, 1, "a"), Line(" ", 2, 2, ""))  # space lost


def test_cap_lines_by_count_and_by_bytes():
    """Whichever cap is reached first; a line weighs its UTF-8 text plus its line end."""
    # Catches: a cap that lets a huge file through, or says nothing was cut when something was.
    lines = tuple(Line("+", None, n, "è" * 3) for n in range(1, 6))          # 5 lines of 6 + 1 bytes
    assert cap_lines(lines, 10, 1000) == (lines, False)                      # under both caps
    assert cap_lines(lines, 2, 1000) == (lines[:2], True)                    # the count cap
    assert cap_lines(lines, 10, 21) == (lines[:3], True)                     # 3 × 7 = 21 bytes fit exactly
    assert cap_lines(lines, 10, 20) == (lines[:2], True)                     # the third would pass 20
    assert cap_lines(lines, 5, 35) == (lines, False)                         # both caps met exactly: nothing cut
    assert cap_lines((), 0, 0) == ((), False)                                # nothing to cut
