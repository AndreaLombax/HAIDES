"""`model/paths`: confinement to a checkout by path arithmetic, and the one clicked string."""
import pytest                                                                # tables of cases

from ade.model.paths import Clicked, OutsideRoot, clean_clicked, is_inside, relative_to_root  # under test

ROOT = "/home/user/project-1"                                                # a checkout, made up


@pytest.mark.parametrize("path, inside", [
    (ROOT, True), (ROOT + "/", True), (ROOT + "/src/a.py", True), (ROOT + "//src//a.py", True),  # the root, under it
    (ROOT + "/src/../b.py", True),                                           # `..` that stays inside
    (ROOT + "/..", False), (ROOT + "/../project-1-old/a.py", False), (ROOT + "/src/../../x", False),  # `..` out
    ("/home/user/project-10/a.py", False), ("/home/user/project-1x", False),  # a sibling with the same prefix
    ("/etc/passwd", False), ("/", False), ("/home/user", False),             # absolute paths outside
    ("", False), ("src/a.py", False), ("./src/a.py", False), (ROOT + "/a\x00b", False),  # empty, relative, a NUL
])
def test_is_inside(path, inside):
    """Inside means the root or under it, segment by segment, after folding `..`; nothing relative is inside."""
    # Catches: a prefix test on strings (`project-10` under `project-1`), or `..` walking out of the checkout.
    assert is_inside(ROOT, path) is inside                                   # written out above


def test_is_inside_a_root_of_slash_and_an_empty_root():
    """`/` holds every absolute path; an empty root holds nothing."""
    assert is_inside("/", "/etc") and is_inside("/", "/")                    # everything absolute
    assert not is_inside("", ROOT) and not is_inside("relative", "relative/a")  # no absolute root, no inside


def test_relative_to_root():
    """Forward slashes, `""` for the root itself, `..` folded first."""
    assert relative_to_root(ROOT, ROOT + "/src/a.py") == "src/a.py"          # under the root
    assert relative_to_root(ROOT, ROOT) == "" == relative_to_root(ROOT + "/", ROOT)  # the root itself
    assert relative_to_root(ROOT, ROOT + "/src/./x/../a b.py") == "src/a b.py"  # folded; a space kept
    assert relative_to_root("/", "/etc/hosts") == "etc/hosts"                # under `/`


@pytest.mark.parametrize("path", [ROOT + "/../x", "/home/user/project-10/a", "/etc", "", "src/a.py"])
def test_relative_to_root_refuses_outside(path):
    """`..` out, a sibling with the same prefix, an absolute path outside, an empty or relative string."""
    # Catches: a path outside the checkout made relative by cutting characters, then opened.
    with pytest.raises(OutsideRoot):                                         # refused
        relative_to_root(ROOT, path)                                         # checked


@pytest.mark.parametrize("text, kind, value", [
    ("/home/user/project-1/src/a.py", "path", "/home/user/project-1/src/a.py"),  # a plain path
    ("src/a.py:12", "path", "src/a.py"), ("src/a.py:12:3", "path", "src/a.py"),  # a line, a line and a column
    ('"src/a.py:12",', "path", "src/a.py"), ("(src/a.py)", "path", "src/a.py"),  # quoted, bracketed
    ("`src/a.py`.", "path", "src/a.py"), ("[README.md]:", "path", "README.md"),  # backticks, punctuation after
    ("src/a.py)", "path", "src/a.py"), ("(src/a.py", "path", "src/a.py"),     # a bracket left alone at either end
    ("Makefile", "path", "Makefile"), ("../a.py", "path", "../a.py"),        # no slash; `..` is the backend's to refuse
    ("https://example.com/a?b=c#d", "url", "https://example.com/a?b=c#d"),   # an address kept whole
    ("<https://example.com/x>.", "url", "https://example.com/x"),            # in angle brackets, then a stop
    ("https://example.com/wiki/Foo_(bar)", "url", "https://example.com/wiki/Foo_(bar)"),  # a balanced bracket stays
    ("(https://example.com/a)", "url", "https://example.com/a"),             # the surrounding pair goes
    ("HTTP://EXAMPLE.COM", "url", "HTTP://EXAMPLE.COM"),                     # the scheme in any case
])
def test_clean_clicked(text, kind, value):
    """Quotes, brackets and trailing punctuation dropped; `:line[:col]` cut from a path; an address kept whole."""
    assert clean_clicked(text) == Clicked(kind, value)                       # written out above


@pytest.mark.parametrize("text", [
    "", "   ", "...", "()", '""', "two words", "a\tb", "a\nb", "\x1b[31m", "mailto:x@example.com",
    "file:///etc/passwd", "javascript:alert(1)", "ftp://example.com/a", "https://", "https:///path", "https:// x",
])
def test_clean_clicked_refuses_everything_else(text):
    """Empty, spaces, control characters, an address of another scheme, an address with no host: nothing opened."""
    # Catches: a `file:`, `javascript:` or `mailto:` string handed to the browser, or a sentence read as a path.
    assert clean_clicked(text) is None                                       # nothing else is opened
