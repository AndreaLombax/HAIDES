"""`model/terminal_font`: the family and size of GNOME Terminal's default profile, read
from dumps written here (made-up ids and fonts), GNOME's own defaults applied to what a dump leaves out. Expected
values are written out here, never produced by the code under test."""
from pathlib import Path                                                     # the shared fixture

import pytest                                                                # refusals

from ade.model.terminal_font import GNOME_DEFAULT_PROFILE, NoTerminalFont, TerminalFont, parse_font, terminal_font

FIXTURE = Path(__file__).resolve().parents[3] / "tests" / "fixtures" / "terminal-profiles.dconf"  # every fake run's
A, B = "00000000-0000-4000-8000-0000000000aa", "00000000-0000-4000-8000-0000000000bb"  # made-up profile ids


def dump(*sections: str, default: "str | None" = None) -> str:
    """A dump of the profiles' folder: the list of A and B, `default=` when given, then the sections."""
    head = f"[/]\nlist=['{A}', '{B}']\n" + (f"default='{default}'\n" if default else "")  # the folder's keys
    return head + "\n" + "\n".join(sections)                                 # as `dconf dump` prints it


def test_the_default_profiles_own_font_in_the_pages_pixels():
    """`default=` names B; B stores its font and does not use the system's: its family, 11 pt → 15 px."""
    # Catches: the first listed profile read instead of the default one, or points taken for pixels.
    text = dump(f"[:{A}]\nfont='Source Code Pro 9'\nuse-system-font=false\n",
                f"[:{B}]\nfont='Hack Nerd Font Mono Bold 11'\nuse-system-font=false\n", default=B)
    assert terminal_font(text) == TerminalFont("Hack Nerd Font Mono", 15)    # style word dropped; 11 × 96/72 = 14.67


def test_absent_keys_take_gnomes_defaults():
    """No `default=`: GNOME's profile id; no `use-system-font`: true (the system's font, none here); no `font`: GNOME's
    `Monospace 12` when the system's font is not used."""
    # Catches: «no default» read as the first listed profile (every fake run would change font), or an absent
    # `use-system-font` read as false.
    with pytest.raises(NoTerminalFont, match="not in the dump"):             # GNOME's id is not listed here
        terminal_font(dump(f"[:{A}]\nfont='Source Code Pro 9'\nuse-system-font=false\n"))
    gnome = f"[:{GNOME_DEFAULT_PROFILE}]\nfont='Source Code Pro 9'\n"         # use-system-font left out
    with pytest.raises(NoTerminalFont, match="uses the system's font"):      # true by GNOME's schema
        terminal_font(dump(gnome))
    plain = f"[:{GNOME_DEFAULT_PROFILE}]\nuse-system-font=false\n"           # no font of its own
    assert terminal_font(dump(plain)) == TerminalFont("Monospace", 16)       # GNOME's `Monospace 12` → 16 px


def test_use_system_font_true_or_no_profile_or_an_unreadable_font_names_none():
    """Each of these keeps the page's own default: the caller says the reason once in the log."""
    # Catches: a guess drawn on screen where the terminal names no font of its own.
    with pytest.raises(NoTerminalFont, match="uses the system's font"):
        terminal_font(dump(f"[:{B}]\nfont='Source Code Pro 9'\nuse-system-font=true\n", default=B))
    with pytest.raises(NoTerminalFont, match="not in the dump"):             # named, but never written
        terminal_font(dump(default=B))
    with pytest.raises(NoTerminalFont, match="names no size"):               # a font with no size
        terminal_font(dump(f"[:{B}]\nfont='Source Code Pro'\nuse-system-font=false\n", default=B))
    with pytest.raises(NoTerminalFont):                                      # not a dump at all
        terminal_font("made-up words, no section")


def test_the_shared_fixture_names_no_font():
    """The fixture every fake run reads (unchanged) has no `default=` and no GNOME profile: none, so every fake run
    keeps Hack Nerd Font Mono 13 px."""
    # Catches: a rule that would move every fake run's geometry (written at 13 px) to Monospace 16 px.
    with pytest.raises(NoTerminalFont, match="not in the dump"):
        terminal_font(FIXTURE.read_text(encoding="utf-8"))


def test_pango_descriptions_and_the_sizes_range():
    """Sizes in points or pixels, decimals, style words, held inside 9..24."""
    # Catches: a style word kept in the family (no such family exists), or a size outside the setting's range.
    assert parse_font("Monospace 12") == TerminalFont("Monospace", 16)       # 12 × 96/72
    assert parse_font("Source Code Pro Medium Italic 10.5") == TerminalFont("Source Code Pro", 14)  # 14.0
    assert parse_font("Liberation Mono 15px") == TerminalFont("Liberation Mono", 15)  # pixels as they are
    assert parse_font("Hack 4") == TerminalFont("Hack", 9) and parse_font("Hack 40") == TerminalFont("Hack", 24)
    for bad in ("", "12", "Bold 12", None, 12):                              # no family, or not text
        with pytest.raises(NoTerminalFont):
            parse_font(bad)
