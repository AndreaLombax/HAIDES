"""The file kinds by the name alone: nine kinds, each drawn as one dim glyph of its own on the page, decided by ONE
pure rule in `model/` from a path's last part (first match, case ignored), never by the page.
"""
import pytest                                                                # cases

from ade.model.filekind import (ARCHIVE, BINARY, CODE, DATA, IMAGE, OTHER, PDF, TABLE, TEXT,  # under test
                                file_kind)

NAMES = [                                                                    # two names of each kind, written out
    ("loader.py", CODE), ("Makefile", CODE), ("README.md", TEXT), ("LICENSE", TEXT), ("guide.pdf", PDF),
    ("shot.JPG", IMAGE), ("diagram.svg", IMAGE), ("pages.csv", TABLE), ("data.tsv", TABLE), ("site.yaml", DATA),
    (".gitignore", DATA), ("guide-1.2.tar.gz", ARCHIVE), ("app.whl", ARCHIVE), ("librender.so", BINARY),
    ("cache.pyc", BINARY), ("notes.unknownext", OTHER), ("py", OTHER), ("docs/README.md", TEXT),
    ("docs/LICENSE", TEXT), ("build/Makefile", CODE), ("src.py/notes", OTHER)]


@pytest.mark.parametrize("name, kind", NAMES)
def test_each_kind_by_the_name(name, kind):
    # Catches: a kind decided by anything but the last part's name (a folder's name read, a whole name such as
    # LICENSE missed below a folder), a case-sensitive extension, or a table kept with its old kind (csv as data).
    assert file_kind(name) == kind


def test_the_kinds_are_the_words_the_page_reads():
    # Catches: a kind renamed, so that the page's table of glyphs would draw it as a plain file.
    assert [CODE, TEXT, PDF, IMAGE, DATA, TABLE, ARCHIVE, BINARY, OTHER] == [
        "code", "text", "pdf", "image", "data", "table", "archive", "binary", "other"]
