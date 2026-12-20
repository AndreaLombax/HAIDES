"""`model/palette_import`: a VS Code colour theme and a GNOME Terminal profile → a palette.

`tests/fixtures/vscode-theme-open.json` is written by hand in the layout of VS Code's default themes, with made-up
colours. `tests/fixtures/terminal-profiles.dconf` is the real format of `dconf dump` with made-up colours, names
and ids (seven listed profiles, all with a palette, and one unlisted section).
"""
from pathlib import Path                                                     # the fixtures' place

import pytest                                                                # tables of cases

from ade.model import palette, palette_import                                # under test, and what follows it
from ade.model.palette import TEXT_ROLES, PaletteError                       # the roles that must read; the error
from ade.model.palette_import import Profile                                 # one terminal profile

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures"                  # written by hand or rewritten
THEME = (FIXTURES / "vscode-theme-open.json").read_text(encoding="utf-8")   # a VS Code theme, comments included
DUMP = (FIXTURES / "terminal-profiles.dconf").read_text(encoding="utf-8")   # `dconf dump` of the profiles
FIRST = "00000000-0000-4000-8000-000000000001"                               # the first listed profile


def test_vscode_theme_yields_palette():
    """The theme's terminal colours become a palette that derives and passes the limits."""
    # Catches: comments or trailing commas refused, the editor's ground used over the terminal's, the 16 out of order.
    p = palette_import.from_vscode_theme(THEME, "Made-up Open Dark")         # the fixture
    assert (p.name, p.kind, p.ground, p.text, p.cursor) == (
        "Made-up Open Dark", "dark", "#15171e", "#d0d4dc", "#ffcc66")        # terminal.* win over editor.*
    assert p.ansi == ("#22252e", "#d9534f", "#5cb85c", "#d4b44a", "#4a90d9", "#b06ad9", "#3fb6b2", "#c8ccd4",
                      "#5a5f6b", "#f06560", "#7ad67a", "#f0d264", "#6aa8f0", "#c98af0", "#5fd0cc", "#f2f4f8")
    usable = palette.apply_limits(palette.derive(p))                         # the import's pipeline
    assert all(palette.contrast(usable.roles[r], usable.ground) >= 4.5 for r in TEXT_ROLES)  # every text role reads
    assert palette_import.vscode_include(THEME) == "./made-up-base.json"     # the include, as written


def test_vscode_include_is_overridden_by_the_theme():
    """The include gives what the theme leaves out; the theme's own keys win; the include's type is used."""
    base = """{ "type": "light", // the base's kind
        "colors": {"editor.background": "#fafafa", "editor.foreground": "#202020",
                   "terminal.ansiRed": "#000001", "terminal.ansiBlue": "#0000aa",}}"""  # a made-up base
    own = {f"terminal.ansi{n}": c for n, c in zip(
        ("Black", "Red", "Green", "Yellow", "Magenta", "Cyan", "White", "BrightBlack", "BrightRed",
         "BrightGreen", "BrightYellow", "BrightBlue", "BrightMagenta", "BrightCyan", "BrightWhite"),
        ("#101010", "#a01010", "#10a010", "#a0a010", "#a010a0", "#10a0a0", "#b0b0b0", "#505050", "#c02020",
         "#20c020", "#c0c020", "#2020c0", "#c020c0", "#20c0c0", "#e0e0e0"))}  # every colour but the blue
    theme = '{"include": "./base.json", "colors": ' + str(own).replace("'", '"') + "}"  # a theme without a type
    p = palette_import.from_vscode_theme(theme, "made-up child", base)       # with its include's text
    assert (p.kind, p.ground, p.text, p.cursor) == ("light", "#fafafa", "#202020", "#202020")  # from the base
    assert (p.ansi[1], p.ansi[4]) == ("#a01010", "#0000aa")                  # the theme's red wins; the base's blue
    assert palette_import.vscode_include(theme) == "./base.json" and palette_import.vscode_include(base) is None


@pytest.mark.parametrize("theme, named", [
    ('{"colors": {"editor.background": "#000000", "editor.foreground": "#ffffff"}}', "terminal"),  # no terminal.*
    ('{"colors": {"terminal.ansiRed": "#ff0000", "editor.background": "#000000", "editor.foreground": "#fff"}}',
     "black"),                                                               # some, not all: the first missing named
    ('{"colors": {"terminal.ansiBlack": "#000000"}}', "ground"),             # no ground at all
    ('{"colors": {"terminal.ansiBlack": "black", "editor.background": "#000"}}', "text"),  # no text, checked first
    ("[1, 2]", "theme"), ("{ /* never closed", "theme"), ("not json", "theme"), ('{"colors": 3}', "terminal"),
])
def test_vscode_theme_refused(theme, named):
    """No terminal colours, one missing, no ground or text, not a JSON object: `PaletteError` naming it."""
    # Catches: an import that writes a half palette into themes/ instead of refusing with a reason.
    with pytest.raises(PaletteError) as caught:                              # refused
        palette_import.from_vscode_theme(theme, "made-up")                   # imported
    assert caught.value.colour == named                                      # named


def test_vscode_colour_forms():
    """`#rgb`, `#rrggbbaa` laid over the ground (rounded half up), upper case; a colour that is not one refused."""
    names = ("Black", "Red", "Green", "Yellow", "Blue", "Magenta", "Cyan", "White")  # the eight normal ones
    colours = {f"terminal.ansi{n}": "#808080" for n in names}                # all grey
    colours.update({f"terminal.ansiBright{n}": "#C0C0C0" for n in names})    # upper case
    colours.update({"terminal.background": "#1a1c24", "terminal.foreground": "#fff",  # `#rgb`
                    "terminal.ansiRed": "#ffffff80", "terminal.ansiGreen": "#0f08"})  # half and a short alpha
    p = palette_import.from_vscode_theme('{"colors": ' + str(colours).replace("'", '"') + "}", "made-up")
    assert (p.ground, p.text, p.ansi[8]) == ("#1a1c24", "#ffffff", "#c0c0c0")  # as written, lower case
    assert p.ansi[1] == "#8d8e92"                                            # 255×128/255 + (26,28,36)×127/255
    assert p.ansi[2] == "#0c9511"                                            # #00ff00 at 136/255: 12.1, 149.1, 16.8
    assert p.kind == "dark"                                                  # no type: read from the ground
    colours["terminal.ansiBlue"] = "#12345"                                  # five digits
    with pytest.raises(PaletteError) as caught:                              # refused
        palette_import.from_vscode_theme('{"colors": ' + str(colours).replace("'", '"') + "}", "made-up")
    assert caught.value.colour == "blue"                                     # ours, named


def test_terminal_profile_yields_palette():
    """A listed profile with its own colours becomes a palette: `#RRRRGGGGBBBB` read by its first two
    digits per channel, the cursor as the text, the kind from the ground."""
    # Catches: the second pair of digits read, the 16 out of order, or a profile's colours mixed with another's.
    profile = palette_import.parse_profiles(DUMP)[0]                         # the first listed profile
    assert profile == Profile(FIRST, "Profile 1", True, None, "#3779b1", "#156075", (
        "#4cda26", "#8453d7", "#bbcd88", "#f34739", "#2ac0ea", "#623a9b", "#99b44c", "#d12dfd",
        "#08a7ae", "#40215f", "#779b10", "#af14c1", "#e68e72", "#1e0823", "#5581d4", "#8cfb85"))
    p = palette_import.from_terminal_profile(profile)                        # the import
    assert (p.name, p.kind, p.ground, p.text, p.cursor, p.ansi) == (
        "Profile 1", "dark", "#3779b1", "#156075", "#156075", profile.ansi)  # L* of #3779b1 is 49.1: dark
    usable = palette.apply_limits(palette.derive(p))                         # the import's pipeline
    assert all(palette.contrast(usable.roles[r], usable.ground) >= 4.5 or r in usable.failed for r in TEXT_ROLES)
    pairs = palette_import.parse_profiles(DUMP.replace("#37377979B1B1", "#373A797CB1B4"))[0]  # pairs that differ
    assert pairs.ground == "#3779b1"                                         # `37`3A `79`7C `B1`B4: the first two


def test_profiles_are_those_of_the_list_in_its_order():
    """Seven listed profiles in the list's order, by their visible names; the unlisted section is not one."""
    profiles = palette_import.parse_profiles(DUMP)                           # every listed profile
    assert [(p.id[-3:], p.name, p.importable) for p in profiles] == [
        ("001", "Profile 1", True), ("002", "Profile 3", True), ("003", "Profile 6", True),
        ("004", "Profile 2", True), ("005", "Profile 4", True), ("006", "Profile 7", True),
        ("007", "Profile 5", True)]                                          # `…008` is not in the list
    assert profiles[1].ground == "#5170bb" and profiles[1].text == "#2f577f"  # `#51517070BBBB`, `#2F2F57577F7F`


NO_COLOURS = """[/]
list=['00000000-0000-4000-8000-0000000000aa', '00000000-0000-4000-8000-0000000000bb', '00000000-0000-4000-8000-0000000000cc', '00000000-0000-4000-8000-0000000000dd', '00000000-0000-4000-8000-0000000000ee']

[:00000000-0000-4000-8000-0000000000aa]
use-theme-colors=true
visible-name='Follows the theme'

[:00000000-0000-4000-8000-0000000000bb]
use-theme-colors=false
visible-name='It\\'s the defaults'

[:00000000-0000-4000-8000-0000000000dd]
visible-name='Nothing said about colours'
background-color='#000000000000'
foreground-color='#FFFFFFFFFFFF'

[:00000000-0000-4000-8000-0000000000ee]
use-theme-colors=false
background-color='rgb(0,0,0)'
foreground-color='#FFFFFF'
palette=['#000000', '#FFFFFF']
"""                                                                          # the dump's notation, written by hand


def test_profile_without_colours_not_importable():
    """A profile that stores no colours of its own is listed, not importable, with the reason."""
    # Catches: a profile following the system theme imported as black on black, or silently left out of the list.
    profiles = palette_import.parse_profiles(NO_COLOURS)                     # five listed profiles
    assert [(p.name, p.importable) for p in profiles] == [
        ("Follows the theme", False), ("It's the defaults", False), ("00000000-0000-4000-8000-0000000000cc", False),
        ("Nothing said about colours", False), ("00000000-0000-4000-8000-0000000000ee", False)]  # listed, all five
    assert [p.reason for p in profiles] == [
        "follows the system theme: no colours of its own",                   # use-theme-colors=true
        "keeps the default colours: background-color, foreground-color, palette not stored",
        "keeps every default: no colours of its own",                        # no section at all
        "follows the system theme: no colours of its own",                   # not stored: GNOME's default is true
        "its palette holds 2 colours, not 16"]                               # a palette of another length
    for profile in profiles:                                                 # none can be imported
        with pytest.raises(PaletteError) as caught:                          # refused
            palette_import.from_terminal_profile(profile)                    # with its reason
        assert caught.value.reason == profile.reason                         # the same words


def test_profile_other_colour_forms_and_bad_ones():
    """Six-digit and `rgb()` colours are read; an unreadable one makes the profile not importable, said."""
    sixteen = ", ".join(f"'rgb({i},{i},{i})'" for i in range(16))            # sixteen greys in the CSS form
    dump = ("[/]\nlist=['p1', 'p2']\n\n[:p1]\nuse-theme-colors=false\nbackground-color='#0A0B0C'\n"
            f"foreground-color='rgba(250,251,252,0.5)'\npalette=[{sixteen}]\n\n"
            "[:p2]\nuse-theme-colors=false\nbackground-color='blue'\nforeground-color='#FFFFFF'\n"
            f"palette=[{sixteen}]\n\n"
            "[:p3]\nuse-theme-colors=false\nbackground-color='#123456789ABC'\nforeground-color='#FFFFFFFFFFFF'\n"
            f"palette=[{sixteen}]\n").replace("list=['p1', 'p2']", "list=['p1', 'p2', 'p3']")  # one readable, one not
    readable, unreadable, pairs = palette_import.parse_profiles(dump)        # all three listed
    assert (readable.ground, readable.text, readable.ansi[15]) == ("#0a0b0c", "#fafbfc", "#0f0f0f")
    assert pairs.ground == "#12569a"                                         # `12`34 `56`78 `9A`BC: the first two each
    assert not unreadable.importable and unreadable.reason.startswith("an unreadable colour")


def test_a_dump_without_a_list_or_with_a_broken_one():
    """No `list` key: no profile. A `list` that does not parse: refused, named."""
    assert palette_import.parse_profiles("") == () and palette_import.parse_profiles("[/]\nfoo=1\n") == ()
    for raw in ("list=['a', 'b'", "list='a'", "list=[1, 2]"):                # unclosed, not a list, not strings
        with pytest.raises(PaletteError) as caught:                          # refused
            palette_import.parse_profiles(f"[/]\n{raw}\n")                   # parsed
        assert caught.value.colour == "list"                                 # named
