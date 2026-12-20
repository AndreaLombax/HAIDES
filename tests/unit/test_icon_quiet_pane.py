"""H2 (C3 of the look's second round): the app icon's quiet pane as a hollow square in the bars' light tone (a designer, 9 December:
«the black box below the accent being black isn't visible at all in the preview icon being the background grey; we
need to make it white or a lighter color»). In the four drawings of `packaging/icons/src` the dark fill (`#070a0b`) and
its top-edge shade are gone; the pane is ONE even-odd path in `#c9d3d3`, today's outer box less a hole (a ring of 6, 2,
1 and 1 units: a third of the stem, in whole units), with a depth copy in `#5d6a6b` drawn before it where the bars have
one, offset as theirs (+4, +1, +1 in y; none at 16). In the made PNGs at 16, 24 and 32 px every ring pixel (the
rounded corners' four left out) reads at 3:1 or more against the tile beside the pane, and each hole's centre pixel
reads as the tile, never as the depth copy. A small PNG reader (zlib and the five filters) reads the pixels. Expected
values written out.
"""
import json                                                                  # product.json
import struct                                                                # a PNG's chunks
import zlib                                                                  # a PNG's image data
from pathlib import Path                                                     # files

import pytest                                                                # one case per size

from ade.model.palette import contrast                                       # the WCAG ratio

REPO = Path(__file__).resolve().parents[2]                                   # the repository's root
ICONS = REPO / "packaging" / "icons"                                         # the set
SLUG = json.loads((REPO / "product.json").read_text(encoding="utf-8"))["slug"]  # every derived name
RING = ('<path fill="{fill}" fill-rule="evenodd" d="{d}"/>')                 # one pane: a ring, or its depth copy
PANES = {                                                                    # drawing → (its depth copy or None, the ring)
    f"{SLUG}.svg": (
        "M79 74h18a3 3 0 0 1 3 3v22a3 3 0 0 1-3 3H79a3 3 0 0 1-3-3V77a3 3 0 0 1 3-3zM82 80h12v16H82z",  # +4 in y
        "M79 70h18a3 3 0 0 1 3 3v22a3 3 0 0 1-3 3H79a3 3 0 0 1-3-3V73a3 3 0 0 1 3-3zM82 76h12v16H82z"),  # 76,70,24,28
    f"{SLUG}-32.svg": (
        "M20 18h5a1 1 0 0 1 1 1v6a1 1 0 0 1-1 1h-5a1 1 0 0 1-1-1v-6a1 1 0 0 1 1-1zM21 20h3v4h-3z",  # +1 in y
        "M20 17h5a1 1 0 0 1 1 1v6a1 1 0 0 1-1 1h-5a1 1 0 0 1-1-1v-6a1 1 0 0 1 1-1zM21 19h3v4h-3z"),  # 19,17,7,8
    f"{SLUG}-24.svg": ("M15 14h5v6h-5zM16 15h3v4h-3z", "M15 13h5v6h-5zM16 14h3v4h-3z"),  # 15,13,5,6; +1 in y
    f"{SLUG}-16.svg": (None, "M9 8h4v4H9zM10 9h2v2h-2z"),                    # 9,8,4,4; no depth copy at 16
}
BOXES = {16: ((9, 8, 4, 4), (10, 9, 2, 2), False),                           # px → (outer, hole, rounded corners)
         24: ((15, 13, 5, 6), (16, 14, 3, 4), False),
         32: ((19, 17, 7, 8), (21, 19, 3, 4), True)}


def unfiltered(rows: bytes, width: int, height: int, step: int) -> list[bytes]:
    """A PNG's scanlines with their filters undone (None, Sub, Up, Average, Paeth), `step` bytes a pixel."""
    out, prior, size = [], bytes(width * step), width * step                 # the lines; the line above; its length
    for y in range(height):                                                  # each scanline
        kind, line = rows[y * (size + 1)], bytearray(rows[y * (size + 1) + 1:(y + 1) * (size + 1)])  # filter, bytes
        for i in range(size):                                                # each byte, left to right
            a, b = line[i - step] if i >= step else 0, prior[i]              # left, above
            c = prior[i - step] if i >= step else 0                          # above left
            p = a + b - c                                                    # Paeth's estimate
            near = a if abs(p - a) <= abs(p - b) and abs(p - a) <= abs(p - c) else (b if abs(p - b) <= abs(p - c) else c)
            line[i] = (line[i] + (0, a, b, (a + b) // 2, near)[kind]) & 0xFF  # the filter undone
        out.append(bytes(line)); prior = bytes(line)                         # kept; the next line's above
    return out                                                               # every line, raw


def pixels(path: Path) -> list[list[tuple[int, int, int]]]:
    """The PNG's pixels as rows of (r, g, b): 8 bits a channel, RGB or RGBA, not interlaced."""
    data, at, idat, head = path.read_bytes(), 8, b"", None                   # past the signature
    while at < len(data):                                                    # each chunk
        length, kind = struct.unpack(">I4s", data[at:at + 8])                # its length and type
        body, at = data[at + 8:at + 8 + length], at + 12 + length            # its data; past its CRC
        if kind == b"IHDR":                                                  # the size and the format
            head = struct.unpack(">IIBBBBB", body)                           # width, height, depth, colour, …
        elif kind == b"IDAT":                                                # the image data, maybe in parts
            idat += body                                                     # joined
    width, height, depth, colour, _c, _f, interlace = head                   # the format
    assert depth == 8 and colour in (2, 6) and interlace == 0, head          # the forms Chrome writes
    step = 4 if colour == 6 else 3                                           # RGBA or RGB
    lines = unfiltered(zlib.decompress(idat), width, height, step)           # raw scanlines
    return [[tuple(line[x * step:x * step + 3]) for x in range(width)] for line in lines]  # (r, g, b) each


def hexed(rgb: tuple[int, int, int]) -> str:
    """`#rrggbb` of a pixel."""
    return "#%02x%02x%02x" % rgb                                             # as the palette writes colours


@pytest.mark.parametrize("name", sorted(PANES))
def test_each_quiet_pane_is_a_light_ring_with_no_dark_fill(name):
    # Catches: the dark fill or its top-edge shade left (the pane invisible on a grey ground), a ring of another
    # width or place, or a depth copy missing, misplaced, or drawn over the ring.
    text = (ICONS / "src" / name).read_text(encoding="utf-8")                # the drawing
    copy, ring = PANES[name]                                                 # as stated
    assert "#070a0b" not in text and "#000000" not in text, name             # the fill and its shade gone
    want = RING.format(fill="#c9d3d3", d=ring)                               # the ring, in the bars' light tone
    assert text.count(want) == 1 and text.count('fill-rule="evenodd"') == (1 if copy is None else 2), name
    if copy is not None:                                                     # the bars have a depth copy here
        under = RING.format(fill="#5d6a6b", d=copy)                          # in the bars' depth tone
        assert text.count(under) == 1 and text.index(under) < text.index(want), name  # drawn before the ring


@pytest.mark.parametrize("px", sorted(BOXES))
def test_the_ring_reads_on_the_tile_and_the_hole_is_the_tile(px):
    # Catches: a ring that blurs into the tile at 1:1 (the pane still invisible), or a hole the depth copy fills (a
    # grey block instead of a hollow square).
    image = pixels(ICONS / "hicolor" / f"{px}x{px}" / "apps" / f"{SLUG}.png")  # the made PNG
    (x, y, w, h), (hx, hy, hw, hh), rounded = BOXES[px]                      # the stated boxes
    tile = image[y + h // 2][x - 1]                                          # the tile beside the pane
    corners = {(x, y), (x + w - 1, y), (x, y + h - 1), (x + w - 1, y + h - 1)} if rounded else set()  # soft edges
    ring = [(i, j) for j in range(y, y + h) for i in range(x, x + w)
            if not (hx <= i < hx + hw and hy <= j < hy + hh) and (i, j) not in corners]  # the band's pixels
    weak = {(i, j): round(contrast(hexed(image[j][i]), hexed(tile)), 2) for i, j in ring
            if contrast(hexed(image[j][i]), hexed(tile)) < 3.0}               # below 3:1
    assert weak == {}, (px, hexed(tile), weak)
    centre = image[hy + hh // 2][hx + hw // 2]                               # the hole's centre pixel
    assert max(abs(a - b) for a, b in zip(centre, tile)) <= 2, (px, hexed(centre), hexed(tile))  # the tile itself
