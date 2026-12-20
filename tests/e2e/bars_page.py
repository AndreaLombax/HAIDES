"""What the scroll bars' browser checks share: each region that scrolls, set up on its scene, read as the person sees it
(the room its scroller gives, a row's width, the shells' grid), turned by the browser's own wheel
(`Input.dispatchMouseEvent`, `mouseWheel`, as `tests/e2e/native_page.py` turns it) and watched in the page for the
thumb drawn over its right edge (the page's regions: the one in the layer `body > .scroll-bars` whose `scroller` is the region; the shells: xterm's own
vertical bar and its slider). Nothing here waits a fixed time where a page condition can be read.
"""
from __future__ import annotations

import asyncio                                                               # a smooth scroll's end, sampled
import json                                                                  # values written into page scripts

from tests.e2e.test_window import until                                      # a page condition

NOTCH = 100                                                                  # px one turn of 100 scrolls in this Chrome
PAGE = {"sessions": "#sessions .rows > .list-body", "files": "#files .tree > .list-body", "diff": "#diff-tab .diff-scroll",
        "file": "#filepane .file-body", "agent": "#session-tab .agent-view .items", "panel": "#panel"}  # scrollers
XTERM = {"drawer": "#shell-term", "tab": "#shell-tab .shell-box", "term": "#term"}  # each shell's box
PASTE = ("((sel, text) => { const t = document.querySelector(sel + ' textarea'); const d = new DataTransfer(); "
         "d.setData('text/plain', text); t.dispatchEvent(new ClipboardEvent('paste', "
         "{clipboardData: d, bubbles: true, cancelable: true})); return true; })")  # the browser's paste event
FIGURES = """((sel, xterm) => { const el = document.querySelector(sel); if (!el) return null;
  if (!xterm) { const row = el.firstElementChild; return { cw: el.clientWidth,
    row: row ? Math.round(row.getBoundingClientRect().width * 10) / 10 : null }; }
  const id = el.closest('#shell-tab') ? 'shellTabScreen' : el.closest('#shell') ? 'shellScreen' : 'screen';
  const sw = el.querySelector('.xterm-screen').getBoundingClientRect().width;
  return { cw: el.clientWidth, screen: Math.round(sw * 10) / 10,
    cols: Math.max(...window.__ade[id]().split('\\n').map((r) => r.length)) }; })"""  # B4's figures (the
# shells' `cols`: the longest visible row, a full row of a paste that wraps)
THUMB = """((sel, xterm) => { const el = document.querySelector(sel); if (!el) return null;
  const r = el.getBoundingClientRect(), probe = document.createElement('span');
  probe.style.color = 'var(--dim)'; document.body.append(probe); const dim = getComputedStyle(probe).color; probe.remove();
  const size = getComputedStyle(document.body).getPropertyValue('--bar-size').trim();
  let t = null;
  if (xterm) { const bar = el.querySelector('.xterm-scrollable-element > .scrollbar.vertical');
    t = bar && bar.querySelector('.slider'); if (t) { const o = Number(getComputedStyle(bar).opacity);
      const b = t.getBoundingClientRect(); return { opacity: o, shown: o > 0.5 && b.height > 0, gone: o === 0 || b.height === 0,
        width: Math.round(b.width * 10) / 10, right: Math.round((r.right - b.right) * 10) / 10,
        colour: getComputedStyle(t).backgroundColor, dim, size, events: getComputedStyle(bar).pointerEvents }; }
    return { opacity: 0, shown: false, gone: true, dim, size }; }
  const layer = document.querySelector('body > .scroll-bars');
  const all = layer ? [...layer.children] : [];
  t = all.find((e) => e.scroller === el) || null;
  if (!t) return { opacity: 0, shown: false, gone: true, dim, size, layer: !!layer };
  const o = Number(getComputedStyle(t).opacity), b = t.getBoundingClientRect();
  return { opacity: o, shown: o > 0.5, gone: o === 0, width: Math.round(b.width * 10) / 10,
    right: Math.round((r.right - b.right) * 10) / 10, colour: getComputedStyle(t).backgroundColor, dim, size,
    events: getComputedStyle(t).pointerEvents, top: b.top, height: b.height,
    parent: t.parentElement === layer && layer.parentElement === document.body }; })"""  # the thumb as drawn
ANY_SHOWN = """(() => { const layer = document.querySelector('body > .scroll-bars');
  const page = layer ? [...layer.children].filter((e) => Number(getComputedStyle(e).opacity) > 0).length : 0;
  const xterm = [...document.querySelectorAll('.xterm-scrollable-element > .scrollbar.vertical')]
    .filter((e) => Number(getComputedStyle(e).opacity) > 0 && e.offsetParent !== null).length;
  return { page, xterm }; })()"""                                            # every thumb seen anywhere
CENTRE = ("((sel) => { const r = document.querySelector(sel).getBoundingClientRect();"
          " const x = sel === '#panel' ? r.left + 40 : r.left + r.width / 2;"
          " return [x, r.top + r.height / 2, r.right, r.top, r.bottom]; })")  # where to point: the panel's side, beside
# its column (a list of `js/scroll.makeList` in the column takes the wheel for its own rows)
TOP = "((sel) => document.querySelector(sel).scrollTop)"                     # a page region's place
SCREEN = """((sel) => { const el = document.querySelector(sel);
  const id = el.closest('#shell-tab') ? 'shellTabScreen' : el.closest('#shell') ? 'shellScreen' : 'screen';
  return window.__ade[id](); })"""                                           # a shell's visible rows
STABLE = """((sel, from) => new Promise((done) => { const el = document.querySelector(sel); const seen = [el.scrollTop];
  let n = 0, moved = el.scrollTop !== from; const tick = () => { seen.push(el.scrollTop); n += 1; const k = seen.length;
    moved = moved || el.scrollTop !== from; if (!moved && n < 60) return requestAnimationFrame(tick);
    if ((k > 4 && seen[k - 1] === seen[k - 2] && seen[k - 2] === seen[k - 3]) || n > 240) return done(seen[k - 1]);
    requestAnimationFrame(tick); }; requestAnimationFrame(tick); }))"""      # the place, once it moved (or a second
# passed: an end) and is still over two frames


def words(text_bytes: int = 20 * 1024) -> str:
    """About `text_bytes` of numbered words with no line feed: a paste that wraps into many rows of history."""
    out, n = [], 0                                                           # the words; their number
    while sum(len(w) for w in out) < text_bytes:                             # up to the size
        out.append(f"w{n:05d} ")                                             # seven characters a word
        n += 1                                                               # the next
    return "".join(out)                                                      # one paste


async def figures(page, region: str) -> dict:
    """B4's figures of one region as drawn now."""
    sel, xterm = (XTERM[region], True) if region in XTERM else (PAGE[region], False)  # its box, its kind
    return await page.eval(f"{FIGURES}({json.dumps(sel)}, {json.dumps(xterm)})")


async def thumb(page, region: str) -> dict:
    """The thumb over one region's right edge, as drawn now (or none)."""
    sel, xterm = (XTERM[region], True) if region in XTERM else (PAGE[region], False)  # its box, its kind
    return await page.eval(f"{THUMB}({json.dumps(sel)}, {json.dumps(xterm)})")


async def point(page, region: str, where: str = "centre") -> None:
    """The pointer moved over the region's middle (`centre`), its right edge (`edge`), or out of it (`out`: a point
    of the window far from every region's right edge, over the line over the session)."""
    sel = XTERM.get(region) or PAGE[region]                                  # its box
    x, y, right, top, bottom = await page.eval(f"{CENTRE}({json.dumps(sel)})")  # its middle and edges
    spot = {"centre": (x, y), "edge": (right - 2, y), "out": (720, 12)}[where]  # where the pointer goes
    await page.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": spot[0], "y": spot[1]})


async def turn(page, region: str, delta: float, times: int = 1) -> None:
    """`times` turns of the browser's own wheel over the region's middle, each followed until still."""
    sel = XTERM.get(region) or PAGE[region]                                  # its box
    x, y, *_ = await page.eval(f"{CENTRE}({json.dumps(sel)})")               # its middle
    for _ in range(times):                                                   # one notch at a time
        before = await page.eval(f"{TOP}({json.dumps(sel)})") if region in PAGE else None  # a page region's place
        await page.wheel(x, y, delta)                                        # as a mouse sends it
        if region in PAGE:                                                   # a page region
            await page.eval(f"{STABLE}({json.dumps(sel)}, {json.dumps(before)})")  # moved, then still
        else:                                                                # a shell's grid moves by rows
            await asyncio.sleep(0.25)                                        # its smooth scroll ends


async def place(page, region: str):
    """A region's place: a page region's `scrollTop`, a shell's first visible row."""
    sel = XTERM.get(region) or PAGE[region]                                  # its box
    if region in PAGE:                                                       # a page region
        return await page.eval(f"{TOP}({json.dumps(sel)})")                  # its offset
    return (await page.eval(f"{SCREEN}({json.dumps(sel)})")).split("\n")[0]  # a shell: its first visible row


async def until_thumb(page, region: str, key: str, timeout: float) -> "float | None":
    """Seconds until the region's thumb is `key` (`shown` or `gone`), read in the page; None past `timeout` (the check
    that reads it says so with the rest)."""
    loop = asyncio.get_running_loop()                                        # the clock
    start = loop.time()                                                      # from now
    while loop.time() - start < timeout:                                     # bounded
        if (await thumb(page, region))[key]:                                 # as asked
            return round(loop.time() - start, 2)                             # how long it took
        await asyncio.sleep(0.03)                                            # a short pause
    return None                                                              # never, within the time


async def pasted(page, region: str, text: str) -> None:
    """`text` pasted into a shell's widget (its owner already: a key was typed in it first); its rows drawn."""
    sel = XTERM[region]                                                      # its box
    await page.eval(f"{PASTE}({json.dumps(sel)}, {json.dumps(text)})")       # the browser's paste event
    tail = text.strip().split(" ")[-1]                                       # its last word
    await until(page, f"{SCREEN}({json.dumps(sel)}).replace(/\\n/g, '').includes({json.dumps(tail)})", 15)  # echoed
