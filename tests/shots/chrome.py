"""The one place the pictures' scripts drive headless Chrome, and what it gives back: PNG bytes.

It starts no Chrome of its own: `tests/e2e/cdp.py`'s `Chrome` does, with its fixed flags, its own profile, the
Flatpak's sandbox copy of that profile and `ADE_TEST_BROWSER`. A drawing reaches Chrome as a `data:` address (the
Flatpak cannot read the repository's files); a page of the fake app through its loopback address. The ground is made
transparent through the DevTools protocol (`Emulation.setDefaultBackgroundColorOverride`, alpha 0), never by a flag,
and every picture is taken at a device scale of 1, so that one unit of a drawing is one pixel.
"""
from __future__ import annotations

import asyncio                                                               # the page's load, awaited
import base64                                                                # a drawing as a data address
import contextlib                                                            # one Chrome per run, always closed
import tempfile                                                              # Chrome's own profile folder
from pathlib import Path                                                     # that folder

from tests.e2e.cdp import Chrome, Target                                     # the checks' one browser launcher

TRANSPARENT = {"color": {"r": 0, "g": 0, "b": 0, "a": 0}}                    # the default ground, see-through
LOADED = ("document.readyState === 'complete' && [...document.images].every((i) => i.complete && i.naturalWidth > 0)")


def data_address(kind: str, text: str) -> str:
    """`text` as a `data:` address of the media type `kind`, base64 so that no character needs escaping."""
    return f"data:{kind};base64,{base64.b64encode(text.encode('utf-8')).decode('ascii')}"  # self-contained


def drawing_page(svg: str, width: int, height: int) -> str:
    """A page that holds only the drawing, drawn at `width` × `height` from its top left corner, with no margin."""
    image = data_address("image/svg+xml", svg)                               # the drawing itself
    return ("<!DOCTYPE html><html><head><style>html,body{margin:0;padding:0;background:transparent}"
            f"img{{display:block}}</style></head><body><img src=\"{image}\" width=\"{width}\" "
            f"height=\"{height}\" alt=\"\"></body></html>")                  # nothing else on the page


@contextlib.asynccontextmanager
async def browser():
    """Headless Chrome with a profile in a new temporary folder; closed, and its folder removed, on the way out."""
    with tempfile.TemporaryDirectory(prefix="haides-shots-") as folder:     # removed whatever happens
        chrome = Chrome(Path(folder) / "profile")                            # cdp's launcher, its flags fixed
        await chrome.start()                                                 # headless, on the loopback
        try:
            yield chrome                                                     # the caller's pages
        finally:
            await chrome.close()                                             # the process and its sandbox copy


async def loaded(page: Target, timeout: float = 20.0) -> None:
    """Wait until the page and every image on it are drawn; `TimeoutError` at the deadline."""
    end = asyncio.get_running_loop().time() + timeout                        # bounded
    while not await page.eval(LOADED):                                       # not yet
        if asyncio.get_running_loop().time() > end:                          # gave up
            raise TimeoutError("the page did not load")                      # said
        await asyncio.sleep(0.1)                                             # a pause


async def png_of_svg(chrome: Chrome, svg: str, width: int, height: int) -> bytes:
    """A PNG of `svg` at exactly `width` × `height` pixels, its ground transparent."""
    page = await chrome.new_page(data_address("text/html", drawing_page(svg, width, height)), width, height)
    try:
        await page.send("Emulation.setDefaultBackgroundColorOverride", TRANSPARENT)  # no white behind it
        await loaded(page)                                                   # the drawing decoded
        return await page.screenshot()                                       # the viewport, one unit one pixel
    finally:
        await chrome.close_page(page)                                        # one page per drawing


async def png_of_page(page: Target) -> bytes:
    """A PNG of a page of the fake app as it is drawn now, at its viewport's size."""
    await asyncio.sleep(0.4)                                                 # the last frame painted
    return await page.screenshot()                                           # the window, as a person sees it
