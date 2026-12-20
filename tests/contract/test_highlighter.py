"""Contract of `adapters.highlighter`: its five classes for a Python file, a JavaScript file and an unknown
one, and the promise that every line's pieces join back to it, on the real highlighter and on the fake."""
import pytest                                                                # parametrised texts

from ade.adapters import highlighter as highlighter_module                   # its lexer lookup, patched once
from ade.adapters.highlighter import CLASSES, Highlighter                    # under test
from tests.fakes.highlighter import FakeHighlighter                          # the same lines, uncoloured

TRICKY = ["", "\n", "a", "a\n", "a\n\nb", "x = 1\r\ny = 2\r\n", "\tdef f():\n\t\treturn 'é'\n", "# only a comment",
          "s = '''two\nlines'''\n"]                                          # empty, CRLF, tabs, multi-line tokens


def test_python_pieces_are_classed():
    """`def`, the function's name, a comment, `return`, a string and a number each in their class; the rest
    plain, with neighbours of one class merged. Would catch: classes swapped, or pieces that lose characters."""
    assert Highlighter().tokens("src/app.py", 'def f(x):  # c\n    return "s" + 1\n') == [
        [("keyword", "def"), ("", " "), ("name", "f"), ("", "(x):  "), ("comment", "# c")],
        [("", "    "), ("keyword", "return"), ("", " "), ("string", '"s"'), ("", " + "), ("number", "1")]]


def test_javascript_pieces_are_classed():
    """`const` and `function` are keywords, a string, a comment and a number keep their class.
    Would catch: a lexer chosen by something other than the file name."""
    assert Highlighter().tokens("web/main.js", "const a = 'x'; // c\nfunction g() { return 2; }\n") == [
        [("keyword", "const"), ("", " a = "), ("string", "'x'"), ("", "; "), ("comment", "// c")],
        [("keyword", "function"), ("", " g() { "), ("keyword", "return"), ("", " "), ("number", "2"), ("", "; }")]]


def test_an_unknown_file_is_plain_lines():
    """A name no lexer knows gives every line as one plain piece, an empty line as one empty piece.
    Would catch: an unknown file refused, or guessed from its content."""
    assert Highlighter().tokens("notes.made-up-ext", "one\n\ntwo") == [[("", "one")], [("", "")], [("", "two")]]


@pytest.mark.parametrize("text", TRICKY)
@pytest.mark.parametrize("path", ["a.py", "a.js", "a.made-up-ext"])
@pytest.mark.parametrize("which", ["real", "fake"])
def test_pieces_join_back_to_each_line(which, path, text):
    """For any text: one list per line (a final newline ends the last line), pieces joining back exactly, every
    class one of the five or plain. Would catch: a CR dropped, a tab expanded, or a line added at the end."""
    lines = (Highlighter() if which == "real" else FakeHighlighter()).tokens(path, text)  # either side
    expected = text.split("\n")[:-1] if text.endswith("\n") else (text.split("\n") if text else [])  # the lines
    assert ["".join(piece for _, piece in line) for line in lines] == expected  # joined back, one per line
    assert all(cls in CLASSES + ("",) for line in lines for cls, _ in line)  # only the five, or plain


def test_a_lexer_that_leaves_the_text_gives_the_plain_form(monkeypatch):
    """When a lexer's tokens do not follow the text, the plain form comes back instead of a guess.
    Would catch: pieces that no longer join back to the file's lines."""
    class Wrong:
        """A lexer that skips a character."""
        def get_tokens_unprocessed(self, text):
            """Positions that do not follow the text."""
            yield 0, highlighter_module.Keyword, text[0]                     # the first character
            yield 2, highlighter_module.Keyword, text[2:]                    # one character skipped

    monkeypatch.setattr(highlighter_module, "get_lexer_for_filename", lambda *_a, **_k: Wrong())
    assert Highlighter().tokens("a.py", "abc\nd") == [[("", "abc")], [("", "d")]]  # plain
