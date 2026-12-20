"""The edge peek slides in and out (the person's words:
«It needs some work on the slide in/out animation»), on the fake app with the scene `whole` (every wing hidden as it
starts), the guide's row attached, in headless Chrome at 1440x900. Each motion is recorded in the page by a watch set
up before the pointer moves: at every change of the region's class its animations as the browser reads them (name,
duration, keyframes and their easing, fill), at every `animationend` the region's transform, at every frame its
computed transform; never sampled from here (a motion of 150 ms is shorter than a poll).
1. the left and bottom edges and the right one (the file a fold put away; the top edge opens nothing): the in is
   one animation of 150 ms,
   ease-out, from fully outside its edge to in place, and it ends in place; the out is one animation of 150 ms,
   ease-in, from in place to fully outside, it ends outside and the class goes after it;
2. the pointer coming back during the out (a move dispatched in the page when the out starts, a third of the way in,
   so that a loaded machine cannot let the motion end first): the out turns back from where it is, never further
   out, and the region ends in place, still peeked;
3. under `prefers-reduced-motion: reduce` (`Emulation.setEmulatedMedia`) no animation runs: the class comes at once
   and goes at once, the region never moved;
4. while the bar slides out, a rest at the bottom edge: never two regions with the
   class at once.
Checks 1 and 2 catch a region with no animation (it appears and goes at once); 3 and 4 are guards. No session
is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_peek_slide.py
"""
import asyncio                                                               # the browser and the app's process
import json                                                                  # values written into page scripts

import pytest                                                                # the `browser` marker

from tests.e2e.peek_page import REGIONS, attach_guide, gone, move, peeked, window  # the shared parts of the peek's checks
from tests.e2e.test_peek_file import open_then_fold                          # a file put away
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
EDGES = {"left": (0, 450), "bottom": (720, 899), "right": (1439, 450)}     # a rest at each edge (no top)
AXIS = {"left": (4, -1), "right": (4, 1), "bottom": (5, 1)}                  # the matrix's entry and the way out
RECORD = """((ids, back) => { const rec = window.__slide = {classes: [], ends: [], frames: [], peeks: 0};
  const els = ids.map((id) => document.getElementById(id)), t = (e) => getComputedStyle(e).transform;
  const anims = (e) => e.getAnimations().map((a) => ({name: a.animationName, duration: a.effect.getTiming().duration,
    fill: a.effect.getTiming().fill, frames: a.effect.getKeyframes().map((k) => [k.offset, k.transform, k.easing])}));
  rec.watch = new MutationObserver((list) => { for (const m of list) { const e = m.target;
    rec.classes.push({id: e.id, at: performance.now(), cls: e.className, anims: anims(e), transform: t(e)});
    rec.peeks = Math.max(rec.peeks, document.querySelectorAll('.peek').length);
    if (back && e.classList.contains('peek-out') && !rec.turned) { rec.turned = true;
      const a = e.getAnimations()[0]; if (a) a.currentTime = 50;           // a third of the way out
      const r = back; window.dispatchEvent(new PointerEvent('pointermove', {pointerType: 'mouse', clientX: r[0],
        clientY: r[1], bubbles: true})); } } });
  for (const e of els) { rec.watch.observe(e, {attributes: true, attributeFilter: ['class']});
    e.addEventListener('animationend', (ev) => { if (ev.target === e) rec.ends.push({id: e.id, name: ev.animationName,
      at: performance.now(), transform: t(e), peek: e.classList.contains('peek')}); }); }
  const tick = () => { if (rec.stop) return; for (const e of els) if (e.classList.contains('peek'))
    rec.frames.push({id: e.id, at: performance.now(), transform: t(e), cls: e.className}); requestAnimationFrame(tick); };
  requestAnimationFrame(tick); return 1; })"""                               # every class, end and frame, in the page
TAKE = "(() => { const r = window.__slide; r.stop = true; r.watch.disconnect(); return r; })()"  # the record
DONE = """(id => Promise.all(document.getElementById(id).getAnimations().map((a) => a.finished)).then(() => 1))"""


def shift(transform: str, side: str) -> float:
    """The region's move along its edge's axis, in px, from a computed `transform` (`none` or `matrix(…)`)."""
    if transform in ("none", ""):                                            # in place
        return 0.0
    values = [float(v) for v in transform[transform.index("(") + 1:-1].split(",")]  # matrix(a, b, c, d, e, f)
    return values[AXIS[side][0]]                                             # e for x, f for y


async def record(page, side: str, back: "tuple | None" = None) -> None:
    """The watch on the three regions, from now on (`back`: where a move is dispatched when an out starts)."""
    await page.eval(f"{RECORD}({json.dumps(list(REGIONS.values()))}, {json.dumps(back)})")


async def one_edge(page, side: str) -> dict:
    """Rest at `side` until its region is peeked and its in has ended; out of it until it is gone: the record."""
    await move(page, 720, 450)                                               # in the middle first
    await record(page, side)                                                 # watched from here
    await move(page, *EDGES[side])                                           # at the edge, resting
    await peeked(page, side)                                                 # shown
    await page.eval(f"{DONE}({json.dumps(REGIONS[side])})")                  # its motion ended, in the page
    size = await page.eval(f"(r => [r.width, r.height])(document.getElementById({json.dumps(REGIONS[side])}).getBoundingClientRect())")
    await move(page, 720, 450)                                               # out of it
    await gone(page, side)                                                   # gone
    return {"record": await page.eval(TAKE), "size": size}                   # for the judgement


def judge(side: str, seen: dict) -> list:
    """1: the in and the out, as the page recorded them."""
    rid, rec, fail = REGIONS[side], seen["record"], []                       # the region; the record; failures
    full = seen["size"][0 if AXIS[side][0] == 4 else 1] * AXIS[side][1]      # fully outside, signed
    ins = [c for c in rec["classes"] if c["id"] == rid and "peek-in" in c["cls"].split()]  # the in's start
    outs = [c for c in rec["classes"] if c["id"] == rid and "peek-out" in c["cls"].split()]  # the out's start
    want = lambda kind, frames, ease: [{"name": f"peek-{kind}-{side}", "duration": 150, "fill": "forwards" if kind == "out" else "none",
                                        "frames": frames(ease)}]            # the one animation expected
    f_in = lambda e: [[0, f"translate{'X' if AXIS[side][0] == 4 else 'Y'}({'-' if AXIS[side][1] < 0 else ''}100%)", e], [1, "none", e]]
    f_out = lambda e: [[0, "none", e], [1, f"translate{'X' if AXIS[side][0] == 4 else 'Y'}({'-' if AXIS[side][1] < 0 else ''}100%)", e]]
    # Catches: a region that appears at once, or one that moves another way, length or pace.
    if not ins or ins[0]["anims"] != want("in", f_in, "ease-out"):
        fail.append(f"{side}: the in {ins[0]['anims'] if ins else 'never started'}")
    if not outs or outs[0]["anims"] != want("out", f_out, "ease-in"):
        fail.append(f"{side}: the out {outs[0]['anims'] if outs else 'never started'}")
    ends = {e["name"]: e for e in rec["ends"] if e["id"] == rid}             # each motion's end
    end_in, end_out = ends.get(f"peek-in-{side}"), ends.get(f"peek-out-{side}")
    # Catches: an in that does not end in place, an out that does not end fully outside.
    if not end_in or shift(end_in["transform"], side) != 0:
        fail.append(f"{side}: the in ended {end_in}")
    if not end_out or abs(shift(end_out["transform"], side) - full) > 1 or not end_out["peek"]:
        fail.append(f"{side}: the out ended {end_out}, not at {full}")
    # Catches: the class gone before the out ended (the region snapping away), or never gone.
    gone_at = [c["at"] for c in rec["classes"] if c["id"] == rid and "peek" not in c["cls"].split()]
    if not gone_at or not end_out or gone_at[-1] < end_out["at"]:
        fail.append(f"{side}: the class went at {gone_at}, the out ended at {end_out and end_out['at']}")
    return fail                                                              # empty when it holds


async def three_edges(person) -> dict:
    """The left and bottom edges in turn (the top one opens nothing)."""
    page = person.page                                                       # page 1
    await attach_guide(page)                                                 # the guide's terminal
    return {side: await one_edge(page, side) for side in ("left", "bottom")}


async def right_edge(person) -> dict:
    """The file a fold put away, peeked at the right edge."""
    page = person.page                                                       # page 1
    await attach_guide(page)                                                 # the guide's terminal
    await open_then_fold(page)                                               # a file put away
    return {"right": await one_edge(page, "right")}


async def turned_back(person) -> dict:
    """The bar peeked; out of it, and at the out's start a move back into it (in the page): the record."""
    page = person.page                                                       # page 1
    await attach_guide(page)                                                 # the guide's terminal
    await move(page, 720, 450); await move(page, 0, 450)                     # rest at the left edge
    await peeked(page, "left")
    await page.eval(f"{DONE}('bar')")                                        # in place
    await record(page, "left", back=[100, 450])                              # a move back at the out's start
    await move(page, 900, 450)                                               # out of it: the out starts in 300 ms
    await until(page, "window.__slide.turned === true && !document.getElementById('bar').classList.contains('peek-out')")
    await page.eval(f"{DONE}('bar')")                                        # the turn back ended
    still = await page.eval("[document.getElementById('bar').className, getComputedStyle(document.getElementById('bar')).transform]")
    return {"record": await page.eval(TAKE), "still": still}                 # for the assertions


async def reduced(person) -> dict:
    """Under `prefers-reduced-motion: reduce`: the bar peeked, then left; the record."""
    page = person.page                                                       # page 1
    await page.send("Emulation.setEmulatedMedia", {"features": [{"name": "prefers-reduced-motion", "value": "reduce"}]})
    await attach_guide(page)                                                 # the guide's terminal
    seen = await one_edge(page, "left")                                      # rested, then left
    await page.send("Emulation.setEmulatedMedia", {"features": []})          # back
    return seen


async def two_edges(person) -> dict:
    """The bar peeked; the pointer to the bottom edge, out of it: the bar slides out while the key menu opens."""
    page = person.page                                                       # page 1
    await attach_guide(page)                                                 # the guide's terminal
    await move(page, 720, 450); await move(page, 0, 450)                     # rest at the left edge
    await peeked(page, "left")
    await page.eval(f"{DONE}('bar')")                                        # in place
    await record(page, "bottom")                                             # every class from here
    await move(page, 720, 899)                                               # the bottom edge, out of the bar
    await peeked(page, "bottom")                                             # the key menu opens
    await gone(page, "left")                                                 # the bar gone
    return {"record": await page.eval(TAKE), "now": await page.eval("[...document.querySelectorAll('.peek')].map((e) => e.id)")}


def run(tmp_path, checks, *scenes) -> dict:
    """One window, `checks(person)` in it."""
    async def body():
        async with window(tmp_path, *scenes) as person:                      # every wing hidden
            return await checks(person)
    return asyncio.run(body())                                               # one run


def test_each_edge_slides_in_and_out(tmp_path):
    """The left and bottom edges, then the right one: 150 ms in, ease-out, from outside; 150 ms out, ease-in."""
    seen = run(tmp_path, three_edges)                                        # one window
    seen.update(run(tmp_path / "right", right_edge))                         # another, for the file put away
    fail = [f for side in ("left", "bottom", "right") for f in judge(side, seen[side])]
    assert fail == [], "\n".join(fail)                                       # every edge, every must-be-true, named


def test_a_peek_turns_back_and_reduced_motion_and_one_at_a_time(tmp_path):
    """The out turned back ends in place; no motion under reduced motion; never two peeks at once."""
    seen = {"back": run(tmp_path, turned_back), "calm": run(tmp_path / "calm", reduced),
            "two": run(tmp_path / "two", two_edges)}                         # three windows
    back = seen["back"]                                                      # the turn back
    frames = [shift(f["transform"], "left") for f in back["record"]["frames"] if f["id"] == "bar"]
    # Catches: an out that cannot be called back (the bar gone, or back in from outside: a jump).
    assert back["still"][0].split().count("peek") == 1 and "peek-out" not in back["still"][0], back["still"]
    assert back["still"][1] in ("none", "matrix(1, 0, 0, 1, 0, 0)"), back["still"]
    assert frames and min(frames) > -0.5 * 401 and frames[-1] == 0, frames  # never further out than a third
    calm = seen["calm"]["record"]                                            # reduced motion
    # Guard: no animation under reduced motion; the class straight on and straight off.
    assert all(c["anims"] == [] for c in calm["classes"]) and calm["ends"] == [], calm["classes"]
    peeks = [("peek" in c["cls"].split(), "peek-in" in c["cls"] or "peek-out" in c["cls"]) for c in calm["classes"]
             if c["id"] == "bar"]                                            # each change of the bar's class
    assert peeks and peeks[0] == (True, False) and peeks[-1] == (False, False) and not any(m for _p, m in peeks), peeks
    assert all(f["transform"] == "none" for f in calm["frames"]), calm["frames"][:3]
    # Guard: one peek at a time, the outgoing one included.
    assert seen["two"]["record"]["peeks"] == 1 and seen["two"]["now"] == ["keymenu"], seen["two"]
