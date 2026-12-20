"""The page's icons come from one family, Lucide 1.88.0, under its licence carried whole, read in the page's modules
(never run): T1 `js/lucide`'s first comment holds Lucide's licence whole (its ISC part, the list of the icons derived
from Feather, the MIT part); T2 no page module draws on the old sixteen-unit grid but the mark (`js/mark`); T3 no
string of the page holds a glyph a control used to show (`‹ › ✕ × ↗ ▸ ▾`), but the one menu path in words of
`js/notify`, and no control is made of a bare `+`; T4 every icon a module names, and every glyph of the file kinds'
table, is a drawing of `LUCIDE`.
"""
from pathlib import Path                                                     # the repository

from tests.guard.jswalk import js_files                                      # the page's modules, parsed

ROOT = Path(__file__).resolve().parents[2]                                   # the repository's root
JS = ROOT / "ade/web/js"                                                     # the page's modules
GLYPHS = ("‹", "›", "✕", "×", "↗", "▸", "▾")                                  # the faces the icons replaced
WORDS_EXEMPT = {"js/notify.js"}                                              # its MISSING names a menu path in words
FEATHER = (                                                                  # LICENSE-lucide.txt's line 21, as written
    'airplay, alert-circle, alert-octagon, alert-triangle, aperture, arrow-down-circle, arrow-down-left, '
    'arrow-down-right, arrow-down, arrow-left-circle, arrow-left, arrow-right-circle, arrow-right, arrow-up-circle,'
    ' arrow-up-left, arrow-up-right, arrow-up, at-sign, calendar, cast, check, chevron-down, chevron-left, '
    'chevron-right, chevron-up, chevrons-down, chevrons-left, chevrons-right, chevrons-up, circle, clipboard, '
    'clock, code, columns, command, compass, corner-down-left, corner-down-right, corner-left-down, corner-left-up,'
    ' corner-right-down, corner-right-up, corner-up-left, corner-up-right, crosshair, database, divide-circle, '
    'divide-square, dollar-sign, download, external-link, feather, frown, hash, headphones, help-circle, info, '
    'italic, key, layout, life-buoy, link-2, link, loader, lock, log-in, log-out, maximize, meh, minimize, '
    'minimize-2, minus-circle, minus-square, minus, monitor, moon, more-horizontal, more-vertical, move, music, '
    'navigation-2, navigation, octagon, pause-circle, percent, plus-circle, plus-square, plus, power, radio, rss, '
    'search, server, share, shopping-bag, sidebar, smartphone, smile, square, table-2, tablet, target, terminal, '
    'trash-2, trash, triangle, tv, type, upload, x-circle, x-octagon, x-square, x, zoom-in, zoom-out')


def first_comment(text: str) -> str:
    """The text of the module's first block comment."""
    assert text.startswith("/*"), "the module begins with its licence comment"  # first
    return text[2:text.index("*/")]                                          # its words


def module(name: str):
    """One page module, parsed."""
    return next(f for f in js_files(ROOT) if f.rel == f"ade/web/js/{name}")  # by its file name


def object_keys(js, const: str) -> dict:
    """The pairs of the object literal assigned to `const` in `js`: key → the value's text, quotes taken off."""
    for node in js.nodes():                                                  # every node
        name = node.child_by_field_name("name") if node.type == "variable_declarator" else None
        if name is not None and name.text.decode() == const:                 # the declaration
            pairs = [p for p in node.child_by_field_name("value").named_children if p.type == "pair"]
            unq = lambda n: n.text.decode().strip("\"'")                     # a key or a string, unquoted
            return {unq(p.child_by_field_name("key")): unq(p.child_by_field_name("value")) for p in pairs}
    raise AssertionError(f"no {const} in {js.rel}")                          # the table is missing


def test_lucide_licence_whole():
    # Catches: the licence cut to its ISC part, the Feather list left out or rewritten, or the MIT part missing,
    # while the page draws icons derived from Feather.
    words = first_comment((JS / "lucide.js").read_text())                    # the first comment
    for part in ("ISC License", "Copyright (c) 2026 Lucide Icons and Contributors", FEATHER,
                 "The MIT License (MIT) (for the icons listed above)", "Copyright (c) 2013-present Cole Bemis"):
        assert part in words, part[:60]


def test_no_sixteen_unit_drawing_but_the_mark():
    # Catches: an icon still drawn on the app's old grid beside Lucide's (two families on one screen).
    found = sorted({f.rel for f in js_files(ROOT) if b"0 0 16 16" in f.source})  # modules with the old grid
    assert found == ["ade/web/js/mark.js"]


def test_no_glyph_face_left():
    # Catches: a control or a chevron drawn as a font's glyph again (it sits at the font's own heights, in another
    # family), or a control made of a bare `+`.
    left = [(f.rel, line, text) for f in js_files(ROOT) if f.rel[len("ade/web/"):] not in WORDS_EXEMPT
            for kind, text, line in f.leaves() if kind == "string_fragment" and any(g in text for g in GLYPHS)]
    plus = [(f.rel, line) for f in js_files(ROOT) for callee, args, line in f.calls()
            if callee == "control" and args and args[0].type == "string" and args[0].text.decode().strip("\"'") == "+"]
    assert (left, plus) == ([], [])


def test_every_icon_named_is_drawn():
    # Catches: a control or a file kind naming an icon `LUCIDE` does not hold (drawn as nothing, or an error).
    drawn = set(object_keys(module("lucide.js"), "LUCIDE"))                  # the drawings
    named = [(f.rel, line, args[0].text.decode().strip("\"'")) for f in js_files(ROOT)
             for callee, args, line in f.calls() if callee in ("icon", "lucide") and args and args[0].type == "string"]
    assert [n for n in named if n[2] not in drawn] == [] and named           # literal names, each drawn
    kinds = object_keys(module("look.js"), "KIND_ICONS")                     # the file kinds' glyphs
    assert sorted(set(kinds.values()) - drawn) == []                         # each glyph drawn
