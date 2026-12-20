"""The «ready» mark's green (18 December): ONE colour a palette, drawn from the palette's own `green` and `accent`,
never a role of its own (`model.palette.ROLES` is unchanged) and never either of them as it is.

The rule picked on the board (column 5, «the emerald»): the palette's green at 75 % and its accent at 25 %, mixed in
OKLCH by the shorter arc of the hue (as CSS `color-mix(in oklch, …)` does), then 0.10 less lightness, then its chroma
lowered, a little at a time, until it fits sRGB. It is computed here, not in a sheet, because a browser fits an
out-of-gamut colour by clipping each channel, which moves the green of the light palettes away from the one picked
(measured on the shell's Chromium, 18 December). Pure: no I/O, the page only sets the value it is given
(`model.palette.style_vars`, `--ready`).
"""
from __future__ import annotations

import math                                                                  # cube roots, angles

GREEN_SHARE = 0.75                                                           # the palette's green in the mix
DEEPER = 0.10                                                                # the lightness given away
_STEP = 0.002                                                                # the chroma given away a step
_SLACK = 0.0005                                                              # a channel this far out still fits


def _linear(colour: str) -> tuple[float, float, float]:
    """A `#rrggbb` as three linear-light values, 0 to 1."""
    parts = [int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]              # gamma-encoded, 0 to 1
    return tuple(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in parts)  # linear light


def _oklch(colour: str) -> tuple[float, float, float]:
    """A `#rrggbb` as OKLCH: lightness, chroma, hue in degrees."""
    r, g, b = _linear(colour)                                                # linear light
    l = (0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b) ** (1 / 3)  # the cone responses, cube roots
    m = (0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b) ** (1 / 3)  # the middle cone's
    s = (0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b) ** (1 / 3)  # the short cone's
    big = 0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s             # OKLab's L
    a = 1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s               # its a
    bb = 0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s              # its b
    return big, math.hypot(a, bb), math.degrees(math.atan2(bb, a)) % 360     # lightness, chroma, hue


def _to_linear(lch: tuple[float, float, float]) -> tuple[float, float, float]:
    """An OKLCH colour as three linear-light sRGB values, possibly out of the gamut."""
    big, chroma, hue = lch                                                   # its parts
    a, bb = chroma * math.cos(math.radians(hue)), chroma * math.sin(math.radians(hue))  # back to a and b
    l = (big + 0.3963377774 * a + 0.2158037573 * bb) ** 3                    # the long cone's response
    m = (big - 0.1055613458 * a - 0.0638541728 * bb) ** 3                    # the middle cone's
    s = (big - 0.0894841775 * a - 1.2914855480 * bb) ** 3                    # the short cone's
    return (4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,          # linear red
            -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,         # linear green
            -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s)         # linear blue


def _fitted(lch: tuple[float, float, float]) -> str:
    """An OKLCH colour as `#rrggbb`, its chroma lowered until it fits sRGB."""
    big, chroma, hue = lch                                                   # its parts
    while chroma > 0 and any(c < -_SLACK or c > 1 + _SLACK for c in _to_linear((big, chroma, hue))):  # outside
        chroma -= _STEP                                                      # a little less colour
    parts = [min(1.0, max(0.0, c)) for c in _to_linear((big, max(chroma, 0.0), hue))]  # inside now
    coded = [12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055 for c in parts]  # gamma-encoded
    return "#" + "".join(f"{round(c * 255):02x}" for c in coded)             # as the sheets write a colour


def ready_colour(green: str, accent: str) -> str:
    """The «ready» green of a palette whose `green` and `accent` roles are these `#rrggbb`: the board's rule."""
    g, a = _oklch(green), _oklch(accent)                                     # both in OKLCH
    turn = ((a[2] - g[2] + 180) % 360) - 180                                 # the shorter way between the hues
    rest = 1 - GREEN_SHARE                                                   # the accent's share
    mixed = (g[0] * GREEN_SHARE + a[0] * rest, g[1] * GREEN_SHARE + a[1] * rest, (g[2] + turn * rest) % 360)
    return _fitted((mixed[0] - DEEPER, mixed[1], mixed[2]))                  # deeper, then fitted
