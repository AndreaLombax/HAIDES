"""`model/palette`: a palette file → every role by fixed rules, the two limits, the page's variables.

Colours here are made up or plain primaries; expected values are worked out by hand in the comments.
"""
import pytest                                                                # tables of cases

from ade.model import palette, scale                                         # under test; the measures' names
from ade.model.palette import ANSI_NAMES, REQUIRED, ROLES, TEXT_ROLES, Palette, PaletteError  # names, the error
from ade.model.settings import Settings                                      # font, size, corners

PRIMARIES = ("#000000", "#800000", "#008000", "#808000", "#000080", "#800080", "#008080", "#c0c0c0",
             "#808080", "#ff0000", "#00ff00", "#ffff00", "#0000ff", "#ff00ff", "#00ffff", "#ffffff")  # the 16
FILE = {"name": "made-up primaries", "ground": "#000000", "text": "#ffffff", **dict(zip(ANSI_NAMES, PRIMARIES))}


def without(key):
    """The palette file with `key` left out."""
    return {k: v for k, v in FILE.items() if k != key}                       # one colour missing


@pytest.mark.parametrize("key", REQUIRED)
def test_missing_colour_refused_by_name(key):
    """A file lacking ground, text or one of the 16 is refused, the missing colour named."""
    # Catches: a missing colour silently defaulted (a palette drawn with a colour nobody chose), or an error
    # that does not say which colour to add.
    with pytest.raises(PaletteError) as caught:                              # refused
        palette.from_file(without(key))                                      # one colour missing
    assert caught.value.colour == key and key in str(caught.value)          # named


@pytest.mark.parametrize("key, value", [
    ("ground", "#12345"), ("text", "white"), ("bright_red", "#ff00zz"), ("cursor", "#fff"), ("black", 0),
    ("blue", "#0000ff00"), ("red", None),                                    # short, a word, bad digits, alpha, null
])
def test_malformed_colour_refused_by_name(key, value):
    """A colour that is not `#rrggbb` is refused, named; so is a null for a required one."""
    with pytest.raises(PaletteError) as caught:                              # refused
        palette.from_file({**FILE, key: value})                              # one colour malformed
    assert caught.value.colour == key                                        # named


def test_from_file_keeps_what_is_stated():
    """Name, colours in lower case, the 16 in order, a missing cursor as the text, stated roles only."""
    p = palette.from_file({**FILE, "ground": "#0A0B0C", "roles": {"orange": "#E08020"}})  # upper case accepted
    assert (p.name, p.kind, p.ground, p.text, p.cursor) == ("made-up primaries", "dark", "#0a0b0c", "#ffffff", "#ffffff")
    assert p.ansi == PRIMARIES and p.roles == {"orange": "#e08020"} and p.failed == ()  # stated roles only
    assert palette.from_file({**FILE, "cursor": "#ff8000"}).cursor == "#ff8000"  # a cursor of its own


def test_kind_stated_or_read_from_the_ground():
    """A stated kind is kept; a missing one is light from a ground of lightness L* 50 up; a third kind refused."""
    assert palette.from_file({**FILE, "kind": "light"}).kind == "light"      # stated, even on a black ground
    assert palette.from_file({**FILE, "ground": "#fafafa"}).kind == "light"  # a light ground
    assert palette.from_file({**FILE, "ground": "#767676"}).kind == "dark"   # #767676: L* 49.64
    assert palette.from_file({**FILE, "ground": "#777777"}).kind == "light"  # #777777: L* 50.03
    with pytest.raises(PaletteError) as caught:                              # a kind of no meaning
        palette.from_file({**FILE, "kind": "dim"})                           # neither dark nor light
    assert caught.value.colour == "kind"                                     # named


@pytest.mark.parametrize("roles, named", [
    ({"lilac": "#aa88ff"}, "lilac"), ({"ground": "#111111"}, "ground"), ({"cursor": "#ffffff"}, "cursor"),
    ({"purple": "#zzz"}, "purple"), (["purple"], "roles"),
])
def test_stated_roles_checked(roles, named):
    """A stated role must be a role (not one of the file's own fields) with a colour."""
    with pytest.raises(PaletteError) as caught:                              # refused
        palette.from_file({**FILE, "roles": roles})                          # a bad `roles`
    assert caught.value.colour == named                                      # named


def test_a_file_that_is_not_an_object_refused():
    """A list, or a name that is not text."""
    for bad in (["#000000"], {**FILE, "name": 3}):                           # two shapes
        with pytest.raises(PaletteError):                                    # refused
            palette.from_file(bad)                                           # checked


def test_derive_by_the_fixed_rules():
    """Every role from ground, text and the 16, worked out by hand for black, white and the primaries."""
    # Catches: a rule that drifts (orange not the midpoint, a hue taken from the dim variant on a dark ground).
    roles = palette.derive(palette.from_file(FILE)).roles                    # every role
    assert roles == {
        "ground": "#000000", "text": "#ffffff", "cursor": "#ffffff",         # the file's own
        "raised": "#0f0f0f", "line": "#333333",                              # 255 × 6% = 15.3; × 20% = 51
        "dim": "#999999",                                                    # 40% toward black: 153, 7.4:1 reads
        "purple": "#ff00ff", "blue": "#0000ff", "green": "#00ff00", "red": "#ff0000", "yellow": "#ffff00",  # bright
        "orange": "#ff8000",                                                 # (255+255)/2, (0+255)/2 = 127.5 → 128
        "accent": "#00ffff",                                                 # cyan's brighter one on black
        "syntax_keyword": "#ff00ff", "syntax_string": "#00ff00", "syntax_comment": "#999999",
        "syntax_number": "#00ffff", "syntax_name": "#0000ff",                # cyan's brighter one; the blue
        "diff_added": "#002e00", "diff_removed": "#2e0000",                  # 255 × 18% = 45.9 → 46
    }
    assert list(roles) == list(ROLES)                                        # in ROLES's order


def test_orange_is_the_midpoint_rounded_half_up():
    """The orange is the channel-by-channel midpoint of bright red and bright yellow, a half rounded up."""
    # Catches: Python's `round`, which takes 126.5 to 126 (to the even), so the orange shifts by one step.
    p = palette.from_file({**FILE, "bright_red": "#fd0000", "bright_yellow": "#fffd00"})  # 253 and 255; 0 and 253
    assert palette.derive(p).roles["orange"] == "#fe7f00"                    # (253+255)/2 = 254; 126.5 → 127


def test_derive_on_a_light_ground_takes_the_darker_hues():
    """On white the normal (darker) colours stand out more; dim stops where 4.5:1 still holds."""
    roles = palette.derive(palette.from_file({**FILE, "ground": "#ffffff", "text": "#000000"})).roles
    assert (roles["purple"], roles["green"], roles["syntax_number"]) == ("#800080", "#008000", "#008080")  # normal
    assert roles["dim"] == "#666666"                                         # 40% toward white: 102, 5.7:1 on white


def test_derive_keeps_stated_roles_and_what_follows_them():
    """A stated purple stays, and the keyword colour follows it; a stated orange is not the midpoint."""
    roles = palette.derive(palette.from_file({**FILE, "roles": {"purple": "#aa88ff", "orange": "#e08020"}})).roles
    assert (roles["purple"], roles["syntax_keyword"], roles["orange"]) == ("#aa88ff", "#aa88ff", "#e08020")


def test_contrast_reference_values():
    """WCAG 2: black on white 21:1; #767676 on white 4.54:1 (the darkest grey that passes AA); a colour on itself 1."""
    assert palette.contrast("#000000", "#ffffff") == 21.0 == palette.contrast("#ffffff", "#000000")  # either order
    assert round(palette.contrast("#767676", "#ffffff"), 2) == 4.54          # passes
    assert round(palette.contrast("#777777", "#ffffff"), 2) == 4.48          # just fails
    assert palette.contrast("#3779b1", "#3779b1") == 1.0                     # no contrast


def test_role_failing_a_limit_takes_text_colour():
    """Below 4.5:1 on the ground, or a purple or blue too close to the orange: the text colour, named."""
    # Catches: an unreadable role left on screen, a blue that reads as «needs you», or a fix the panel cannot name.
    limited = palette.apply_limits(palette.derive(palette.from_file(FILE)))  # pure blue on black
    assert limited.roles["blue"] == "#ffffff" and limited.failed == ("blue",)  # #0000ff on black is 2.44:1
    assert limited.roles["purple"] == "#ff00ff" and limited.roles["red"] == "#ff0000"  # those that pass stay
    close = palette.apply_limits(palette.from_file(                          # derived inside, then limited
        {**FILE, "roles": {"orange": "#ff8000", "purple": "#ff8a10", "blue": "#3399ff"}}))  # a purple like the orange
    assert close.roles["purple"] == "#ffffff" and close.failed == ("purple",)  # CIE76 ≈ 4, under 25: too close
    assert close.roles["blue"] == "#3399ff"                                  # a readable blue far from the orange


def test_limits_on_text_and_twice():
    """Text below the limit is named and stays; a second call keeps what the first named."""
    grey = palette.apply_limits(palette.from_file({**FILE, "ground": "#777777", "text": "#888888"}))  # no contrast
    assert "text" in grey.failed and grey.roles["text"] == "#888888"         # named, nothing can replace it
    once = palette.apply_limits(palette.from_file(FILE))                     # blue failed
    assert palette.apply_limits(once).failed == ("blue",) == once.failed     # unchanged by a second call


def test_every_text_role_reads_after_the_limits():
    """Whatever the 16, after `apply_limits` every text role reads on the ground, or is named in `failed`."""
    for ground in ("#000000", "#ffffff", "#777777", "#3779b1"):              # dark, light, mid grey, a blue
        p = palette.apply_limits(palette.from_file({**FILE, "ground": ground, "text": "#ffffff" if ground != "#ffffff" else "#000000"}))
        for role in TEXT_ROLES:                                              # each text role
            assert palette.contrast(p.roles[role], p.ground) >= 4.5 or role in p.failed  # reads, or named


def test_ansi_theme_uses_xterm_names():
    """Background, foreground, cursor and the 16 under xterm's names."""
    theme = palette.ansi_theme(palette.from_file({**FILE, "cursor": "#ff8000"}))  # a cursor of its own
    assert theme == {"background": "#000000", "foreground": "#ffffff", "cursor": "#ff8000",
                     "black": "#000000", "red": "#800000", "green": "#008000", "yellow": "#808000",
                     "blue": "#000080", "magenta": "#800080", "cyan": "#008080", "white": "#c0c0c0",
                     "brightBlack": "#808080", "brightRed": "#ff0000", "brightGreen": "#00ff00",
                     "brightYellow": "#ffff00", "brightBlue": "#0000ff", "brightMagenta": "#ff00ff",
                     "brightCyan": "#00ffff", "brightWhite": "#ffffff"}      # written out


def test_style_vars():
    """One `--<role>` per role, the font as a quoted CSS list, the size in px, the radius by the corners setting, the
    zoom's factor, and every measure of `model/scale` in whole pixels with the line."""
    p = palette.derive(palette.from_file(FILE))                              # every role
    square = palette.style_vars(p, Settings(corners="square"))               # square corners, the other defaults
    assert square["--radius"] == "0px" and square["--size"] == "13px"        # square corners, size 13
    assert square["--font"] == '"Hack Nerd Font Mono", monospace'            # quoted, then the fallback
    assert square["--syntax-keyword"] == "#ff00ff" and square["--diff-added"] == "#002e00"  # `_` written `-`
    assert set(square) == ({"--" + r.replace("_", "-") for r in ROLES} | {"--ready", "--font", "--size", "--radius", "--zoom"}
                           | set(scale.MEASURES) | {"--line-height"})         # the roles, the type, the measures
    assert (square["--control"], square["--s8"], square["--line-height"]) == ("24px", "8px", "19.5px")  # at 100 %
    used = palette.style_vars(p, Settings(size=12, zoom=90))                 # the settings in use
    assert (used["--control"], used["--s8"], used["--line-height"], used["--zoom"]) == ("22px", "7px", "16px", "0.9")
    odd = palette.style_vars(p, Settings(font='My "Odd"\\ Mono\n', size=24, corners="round"))  # quote, backslash
    assert odd["--font"] == '"My \\"Odd\\"\\\\ Mono", monospace' and odd["--radius"] == "6px" and odd["--size"] == "24px"
    assert palette.style_vars(palette.from_file(FILE), Settings())["--orange"] == "#ff8000"  # derived when needed


BUILTIN_FAILED = {                                                           # what the limits name, written out
    "haides": (),                                                            # made for HAIDES: everything reads
    "dark": (),                                                              # its stated red reads (4.64:1)
    "haides-light": (),                                                      # made for HAIDES: everything reads
    "light": (),                                                             # made for ade: everything reads
}
LIGHTER_RED = {                                                              # (stated red, diff_removed), written out
    "dark": ("#f9508c", "#4d2f35"),     # Monokai bright red #f92672 20% toward the text #f8f8f2: 4.64:1 on #272822
}


def cie76(a: str, b: str) -> float:
    """The CIE76 distance of two `#rrggbb` colours (sRGB, D65), worked out here, apart from the code under test."""
    def lab(colour: str) -> "tuple[float, float, float]":
        """CIE L*a*b* of one colour."""
        lin = [(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4) for c in
               (int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5))]          # linear light
        xyz = [sum(m * v for m, v in zip(row, lin)) / w for row, w in zip(
            ((0.4124, 0.3576, 0.1805), (0.2126, 0.7152, 0.0722), (0.0193, 0.1192, 0.9505)), (0.95047, 1.0, 1.08883))]
        f = [t ** (1 / 3) if t > (6 / 29) ** 3 else t / (3 * (6 / 29) ** 2) + 4 / 29 for t in xyz]  # the curve
        return 116 * f[1] - 16, 500 * (f[0] - f[1]), 200 * (f[1] - f[2])    # L*, a*, b*
    return sum((x - y) ** 2 for x, y in zip(lab(a), lab(b))) ** 0.5          # Euclidean in Lab


def test_the_two_dark_palettes_state_a_red_that_reads():
    """`dark` states `red` under `roles`: it reaches 4.5:1 on the ground, is not named in `failed`,
    stays at a CIE76 distance of 25 or more from the orange, and `diff_removed` follows it. The terminal's sixteen
    (the red Claude Code draws with) and `light` are unchanged."""
    # Catches: removed lines written in the text colour on the two dark palettes, a red that reads but looks like
    # «needs you», a diff ground still tinted with the failing red, or the terminal's red changed with the role.
    for name, (red, removed) in LIGHTER_RED.items():                         # the two dark built-ins
        data = palette.BUILTIN[name]                                         # the palette file
        assert data["roles"] == {"red": red}, name                           # the one role stated
        p = palette.apply_limits(palette.from_file(data))                    # the pipeline
        assert p.roles["red"] == red and "red" not in p.failed, name         # kept, not replaced
        assert palette.contrast(red, p.ground) >= palette.MIN_CONTRAST, name  # reads on its ground
        assert cie76(red, p.roles["orange"]) >= 25, name                     # never mistaken for «needs you»
        assert p.roles["diff_removed"] == removed, name                      # the ground tinted with it
        assert p.ansi[ANSI_NAMES.index("bright_red")] == data["bright_red"].lower()  # the terminal's red as it was
    assert "roles" not in palette.BUILTIN["light"]                           # light unchanged


def test_builtin_text_contrast_at_least_4_5():
    """The four built-in palettes: after the limits every text role reads at 4.5:1 on the ground; the
    roles the limits replaced are exactly those written out; a few source values are pinned against typos."""
    # Catches: a built-in palette shipped with an unreadable role, a role failing that nobody reported, a new or
    # missing built-in, or a colour mistyped when copied from its source.
    assert set(palette.BUILTIN) == {"haides", "haides-light", "dark", "light"}  # the four, no more
    for name, data in palette.BUILTIN.items():                               # each built-in
        p = palette.apply_limits(palette.derive(palette.from_file(data)))    # the pipeline of a palette file
        assert (p.name, p.failed) == (name, BUILTIN_FAILED[name])            # named as keyed; failed as written
        assert all(palette.contrast(p.roles[r], p.ground) >= palette.MIN_CONTRAST for r in TEXT_ROLES), name
    dark = palette.BUILTIN["dark"]                                           # the one with a source
    assert (dark["ground"], dark["text"], dark["cursor"]) == ("#272822", "#f8f8f2", "#f8f8f0")  # editor.*
    assert (dark["red"], dark["bright_blue"], dark["bright_magenta"]) == ("#C4265E", "#819aff", "#AE81FF")  # ansi*
    assert (palette.BUILTIN["light"]["kind"], palette.BUILTIN["light"]["ground"]) == ("light", "#fafafa")


def test_a_palette_built_by_hand_is_derived_before_use():
    """`apply_limits` and `style_vars` derive first, so an underived palette is never half-drawn."""
    bare = Palette("bare", "dark", "#000000", "#ffffff", "#ffffff", PRIMARIES, {})  # no role at all
    assert set(palette.apply_limits(bare).roles) == set(ROLES)               # complete
