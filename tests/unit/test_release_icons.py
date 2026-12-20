"""The icon set: every PNG of `packaging/icons/` there at its size, the small sizes drawn from their own hand-tuned
drawings and never scaled from the app icon (read from the manifest `SOURCES.sha256`, itself current), the symbolic
icon the same shapes as the page's 16-unit mark, the social preview 1280 × 640, the packages' configuration wired
to the icons and to the three licence files, and the share of its canvas the icon fills at each size (116 of 128, as
the other apps of a desktop's panel). Names come from `product.json`'s slug. Expected values written out.
"""
import hashlib                                                               # the manifest's digests
import json                                                                  # product.json, the builder's file
import re                                                                    # the drawings' paths
import struct                                                                # a PNG's width and height
import zlib                                                                  # a PNG's image data
from pathlib import Path                                                     # files

from tests.unit.test_icon_quiet_pane import unfiltered                       # a PNG's scanlines, filters undone

REPO = Path(__file__).resolve().parents[2]                                   # the repository's root
ICONS = REPO / "packaging" / "icons"                                         # the set
SLUG = json.loads((REPO / "product.json").read_text(encoding="utf-8"))["slug"]  # every derived name
SIZES = (16, 24, 32, 48, 64, 128, 256, 512)                                  # the hicolor sizes
DRAWN = (16, 24, 32)                                                         # drawn by hand, one unit one pixel
SEEN = {16: 14, 24: 22, 32: 28, 48: 44, 64: 58, 128: 116, 256: 232, 512: 464}  # size → the seen box's side, px


def png_size(path: Path) -> "tuple[int, int]":
    """A PNG's width and height, from its signature and its IHDR chunk."""
    data = path.read_bytes()[:24]                                            # the signature and the first chunk
    assert data[:8] == b"\x89PNG\r\n\x1a\n" and data[12:16] == b"IHDR", path  # a PNG
    return struct.unpack(">II", data[16:24])                                 # width, height


def seen_box(path: Path) -> "tuple[int, int, int, int]":
    """The box of what is seen in a PNG (alpha over 25%): its first and last column, its first and last row."""
    data, at, idat = path.read_bytes(), 8, b""                               # past the signature
    while at < len(data):                                                    # each chunk
        length, kind = struct.unpack(">I4s", data[at:at + 8])                # its length and type
        idat += data[at + 8:at + 8 + length] if kind == b"IDAT" else b""     # the image data, joined
        at += 12 + length                                                    # past its CRC
    width, height = png_size(path)                                           # the size
    assert data[24:26] == bytes((8, 6)), path                                # 8-bit RGBA, as Chrome writes it
    lines = unfiltered(zlib.decompress(idat), width, height, 4)              # raw scanlines
    seen = [(x, y) for y, line in enumerate(lines) for x in range(width) if line[x * 4 + 3] > 255 // 4]  # opaque enough
    xs, ys = [x for x, _y in seen], [y for _x, y in seen]                    # columns and rows
    return min(xs), min(ys), max(xs), max(ys)                                # the box, inclusive


def manifest() -> "dict[str, tuple[str, str | None]]":
    """`SOURCES.sha256`: path → (its sha256, the source it was drawn from, or None for a source)."""
    rows = {}                                                                # by path
    for line in (ICONS / "SOURCES.sha256").read_text(encoding="utf-8").splitlines():  # `<hash>  <path>[  from <src>]`
        digest, path, *origin = line.split("  ")                             # two spaces between fields
        rows[path] = (digest, origin[0].removeprefix("from ") if origin else None)  # the origin's path
    return rows                                                              # every row


def test_every_png_is_there_at_its_size_and_the_two_trees_agree():
    # Catches: a size missing, a PNG at the wrong size (a package would show a blurred icon), or the builder's folder
    # holding other bytes than the hicolor tree.
    for n in SIZES:                                                          # the eight
        hicolor, flat = ICONS / "hicolor" / f"{n}x{n}" / "apps" / f"{SLUG}.png", ICONS / "set" / f"{n}x{n}.png"
        assert png_size(hicolor) == png_size(flat) == (n, n), n              # its size, both trees
        assert hicolor.read_bytes() == flat.read_bytes(), n                  # the same picture
    assert (ICONS / "hicolor" / "scalable" / "apps" / f"{SLUG}.svg").read_bytes() == (ICONS / "src" / f"{SLUG}.svg").read_bytes()
    assert (ICONS / "hicolor" / "symbolic" / "apps" / f"{SLUG}-symbolic.svg").is_file()
    assert png_size(ICONS / "site" / "favicon-32.png") == (32, 32)
    assert png_size(ICONS / "site" / "apple-touch-icon.png") == (180, 180) and (ICONS / "site" / "favicon.svg").is_file()


def test_the_small_sizes_are_drawn_from_their_own_drawings_and_the_manifest_is_current():
    # Catches: a 16, 24 or 32 px icon scaled down from the 128-unit drawing (the hand-tuned pixels lost), or a
    # manifest that no longer says what the files are.
    rows = manifest()                                                        # every row
    for path, (digest, _origin) in rows.items():                             # each file it names
        assert hashlib.sha256((ICONS / path).read_bytes()).hexdigest() == digest, path  # as it is now
    for n in SIZES:                                                          # each size, both trees
        want = f"src/{SLUG}-{n}.svg" if n in DRAWN else f"src/{SLUG}.svg"    # its own drawing, or the app icon
        assert rows[f"hicolor/{n}x{n}/apps/{SLUG}.png"][1] == rows[f"set/{n}x{n}.png"][1] == want, n
    assert rows["site/favicon-32.png"][1] == f"src/{SLUG}-32.svg" and rows[f"src/{SLUG}-16.svg"][1] is None


def test_the_icon_fills_the_same_share_of_its_canvas_at_every_size():
    # Catches: an icon that reads smaller than the other apps' in a panel (what is seen under 0.906 of the canvas),
    # one off centre, or a small drawing not re-fitted. At 48 px the drawing's edges fall at 2.25 and 45.75 px (6 and
    # 122 of 128): the two edge pixels are three quarters covered, so the box is 44 (0.917), the 43.5 the grid allows.
    for n in SIZES:                                                          # the eight
        left, top, right, bottom = seen_box(ICONS / "set" / f"{n}x{n}.png")  # what is seen
        assert right - left + 1 == bottom - top + 1 == SEEN[n], (n, left, top, right, bottom)  # square, its side
        assert abs(left + right + 1 - n) <= 2 and abs(top + bottom + 1 - n) <= 2, (n, left, top, right, bottom)
        assert n < 64 or abs(SEEN[n] / n - 0.906) <= 0.01, n                 # 116 of 128 from 64 px up


def test_the_symbolic_icon_holds_the_marks_sixteen_unit_shapes():
    # Catches: a symbolic icon that drifted from the mark the window draws. The lit square sits third in the
    # drawing and last in the page's two paths: the same shapes in another order.
    svg = (ICONS / "src" / f"{SLUG}-symbolic.svg").read_text(encoding="utf-8")  # round 3's one-colour drawing
    mark = (REPO / "ade" / "web" / "js" / "mark.js").read_text(encoding="utf-8")  # the page's
    page = re.search(r'REST16 = "([^"]+)"', mark).group(1) + re.search(r'LIT16 = "([^"]+)"', mark).group(1)
    shapes = lambda d: sorted(part.strip() + "Z" for part in d.split("Z") if part.strip())  # closed sub-paths
    assert shapes(re.search(r' d="([^"]+)"', svg).group(1)) == shapes(page)  # the same set


def test_the_social_preview_is_github_s_size():
    # Catches: a preview GitHub would crop or refuse.
    assert png_size(ICONS / "site" / "social-preview.png") == (1280, 640)


def test_the_packages_are_wired_to_the_icons_and_the_licence_files():
    # Catches: packages built with the builder's default icon, a window with none, or a package that ships without
    # its licence, notice or third-party notices.
    config = json.loads((REPO / "packaging" / "electron-builder.json").read_text(encoding="utf-8"))  # the fixed part
    assert config["linux"]["icon"] == "/src/packaging/icons/set"             # the builder's folder of sizes
    extra = config["extraResources"]                                         # beside the app
    for name in ("LICENSE", "NOTICE", "THIRD_PARTY_NOTICES.md"):             # the three, by the same names
        assert {"from": f"/src/{name}", "to": name} in extra, name
    assert {"from": "/src/packaging/icons/set/256x256.png", "to": "icon.png"} in extra  # the window's icon
