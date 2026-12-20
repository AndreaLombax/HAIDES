"""Syntax colouring in the backend. The only importer of Pygments (guard): the page receives text
already split into the five classes of `CLASSES`.

Lines are the text split at `\n` (a final `\n` ends the last line, it does not start one; a `\r` stays in its
line), and every line's pieces join back to it exactly: the lexer runs on the text as given, with no newline added
or stripped, and a lexer whose tokens do not follow the text gives the plain form instead of a guess. «name» is the
names a reader looks for (functions, classes, decorators, built-ins, exceptions, tags), not every identifier.
"""
from __future__ import annotations

import posixpath                                                             # the file's name

from pygments.lexers import get_lexer_for_filename                           # the lexer by file name
from pygments.token import Comment, Keyword, Name, Number, Operator, String  # the token families
from pygments.util import ClassNotFound                                      # no lexer for that name

CLASSES = ("keyword", "string", "comment", "number", "name")                 # the five syntax colours; `""` is plain text
_NAMES = (Name.Function, Name.Class, Name.Decorator, Name.Builtin, Name.Exception, Name.Tag)  # the «name» ones


def _class(ttype) -> str:
    """One of `CLASSES` for a Pygments token type, or `""` for plain text."""
    if ttype in Comment:                                                     # comments, docstring-like or not
        return "comment"                                                     # the comment colour
    if ttype in String:                                                      # every string, docstrings included
        return "string"                                                      # the string colour
    if ttype in Number:                                                      # integers, floats, hex…
        return "number"                                                      # the number colour
    if ttype in Keyword or ttype in Operator.Word:                           # `def`, `const`, `and`, `in`…
        return "keyword"                                                     # the keyword colour
    return "name" if any(ttype in family for family in _NAMES) else ""      # a name a reader looks for, or plain


def _line_count(text: str) -> int:
    """How many lines `text` has: none when empty; a final `\n` ends the last line."""
    return 0 if not text else text.count("\n") + (0 if text.endswith("\n") else 1)  # e.g. "a\nb\n" → 2


def _plain(text: str) -> list[list[tuple[str, str]]]:
    """Every line as one plain piece."""
    return [[("", line)] for line in text.split("\n")[:_line_count(text)]]   # the lines, each whole


def _add(pieces: list[tuple[str, str]], cls: str, piece: str) -> None:
    """Append a piece, merged into the last one when the class is the same."""
    if pieces and pieces[-1][0] == cls:                                      # same colour as the one before
        pieces[-1] = (cls, pieces[-1][1] + piece)                            # one piece
    else:                                                                    # a new colour
        pieces.append((cls, piece))                                          # a new piece


class Highlighter:
    """Text → classed pieces; presentation only, part of no gate."""

    def tokens(self, path: str, text: str) -> list[list[tuple[str, str]]]:
        """One list per line of `text`, each of (class, piece) pairs whose pieces join back to the line; the lexer
        is chosen by `path`'s name, and an unknown one gives every line as one plain piece."""
        try:
            lexer = get_lexer_for_filename(posixpath.basename(path), stripnl=False, ensurenl=False)  # text as given
        except ClassNotFound:                                                # no lexer for that name
            return _plain(text)                                              # every line plain
        lines: list[list[tuple[str, str]]] = [[]]                            # the pieces of each line so far
        position = 0                                                         # where the next token must start
        for index, ttype, value in lexer.get_tokens_unprocessed(text):       # positions in the text itself
            if not value:                                                    # an empty token
                continue                                                     # nothing to place
            if index != position or text[index:index + len(value)] != value:  # the lexer left the text
                return _plain(text)                                          # plain, never a guess
            for number, segment in enumerate(value.split("\n")):             # a token may span lines
                if number:                                                   # past a newline
                    lines.append([])                                         # the next line starts
                if segment:                                                  # something on this line
                    _add(lines[-1], _class(ttype), segment)                  # classed
            position = index + len(value)                                    # the next token starts here
        if position != len(text):                                            # the lexer stopped early
            return _plain(text)                                              # plain, never a guess
        return [pieces or [("", "")] for pieces in lines[:_line_count(text)]]  # an empty line is one empty piece
