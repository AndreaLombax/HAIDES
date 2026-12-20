"""H2 (task p9c2e1): the app icon in the palette's colours (the person, 9 December: «the Logo is the old one and not the
newly created»). The four drawings of `packaging/icons/src` (the 128-unit app icon and the hand-tuned 16, 24 and 32)
and the two copies the icon script makes of the app icon (`hicolor/scalable/apps/<slug>.svg`, `site/favicon.svg`)
hold none of round 3's first colours (verdigris and lime) and the palette's ink, bars and flame instead; the 128-unit
app icon holds the flame's aura as its first element: a blur of deviation 5 in a filter of its own, under the lit
square's place, at 0.55. Expected values written out.
"""
import json                                                                  # product.json
import re                                                                    # the colours of a drawing
from pathlib import Path                                                     # files

REPO = Path(__file__).resolve().parents[2]                                   # the repository's root
ICONS = REPO / "packaging" / "icons"                                         # the set
SLUG = json.loads((REPO / "product.json").read_text(encoding="utf-8"))["slug"]  # every derived name
OLD = {"#124a40", "#2e8170", "#1f6b5d", "#0b332c", "#072721", "#5b8d80", "#93c2b3", "#e8f36c", "#c2cf45"}  # round 3's
NEW = {"#050607", "#2b3536", "#131a1b", "#070a0b", "#000000", "#5d6a6b", "#c9d3d3", "#10b8b8", "#0c8f8f"}  # the palette
DRAWINGS = (f"src/{SLUG}.svg", f"src/{SLUG}-16.svg", f"src/{SLUG}-24.svg", f"src/{SLUG}-32.svg",
            f"hicolor/scalable/apps/{SLUG}.svg", "site/favicon.svg")         # the four drawings, the two copies
AURA = ('<defs><filter id="glow" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="5"/>'
        '</filter></defs><rect x="76" y="26" width="24" height="28" rx="3" fill="#10b8b8" opacity="0.55" '
        'filter="url(#glow)"/>')                                             # the aura, as the person's page draws it


def colours(rel: str) -> "set[str]":
    """Every `#rrggbb` a drawing names, lower case."""
    return {c.lower() for c in re.findall(r"#[0-9a-fA-F]{6}\b", (ICONS / rel).read_text(encoding="utf-8"))}


def test_no_drawing_holds_round_three_colours():
    """None of the nine old colours in the four drawings and the two copies; each takes only the palette's."""
    found = {rel: sorted(colours(rel) & OLD) for rel in DRAWINGS}            # the old colours left, per file
    # Catches: a drawing or a copy left in verdigris and lime (the copies follow only when the icon script runs).
    assert all(not old for old in found.values()), found
    # Catches: a colour mistyped in the swap (one not in the table's new column).
    assert all(colours(rel) <= NEW for rel in DRAWINGS), {rel: sorted(colours(rel) - NEW) for rel in DRAWINGS}


def test_the_app_icon_holds_the_flames_aura_first():
    """The 128-unit drawing (and its two copies): the aura is the first thing inside the drawing, under everything."""
    for rel in (f"src/{SLUG}.svg", f"hicolor/scalable/apps/{SLUG}.svg", "site/favicon.svg"):  # the master, its copies
        body = (ICONS / rel).read_text(encoding="utf-8").split(">", 1)[1].lstrip()  # after the opening <svg …>
        # Catches: no aura, an aura drawn over the tile (not first), or another blur, place or strength.
        assert body.startswith(AURA), (rel, body[:200])
