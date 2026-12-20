"""«Attaching…» until the attach's first bytes, with a spinner,
in headless Chrome on the fake app with the scene `loader`. Sampled, never frame-exact (the card
and the bytes travel on two sockets, and bytes are written at the next animation frame):

- a click on `SLOW`: while its pty holds its bytes back the pane shows the card, its title carrying a spinner, over a
  hidden widget; once the card has gone, the first screen's text is on screen and the focus is in the terminal;
- a click on `ASKS` (a question at the end of its turn, «needs you»): while the card covers its pty the question is
  not marked as looked at; once the widget shows (after the loader's bound), it is.

No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_loader_page.py [--shots DIR]
"""
import asyncio                                                               # pauses
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.test_window import click_row, until                           # a row's click; a page condition
from tests.fakes.scenes.loader import ASKS, FIRST_SCREEN, SLOW               # the two held attaches

pytestmark = pytest.mark.browser                                             # collected only with --e2e
WATCH = """(() => { window.__loader = []; const end = performance.now() + 12000;
  const tick = () => { const t = window.__ade.state().terminal, term = document.getElementById('term');
    const title = document.querySelector('.pane-card-title'), card = document.querySelector('.pane-card');
    window.__loader.push({at: Math.round(performance.now()), kind: t.kind, alive: t.alive, session: t.session,
      card: t.card && t.card.kind, drawn: !card.hidden && getComputedStyle(card).display !== 'none',
      spinner: getComputedStyle(title, '::before').content, term: (e => getComputedStyle(e).visibility === 'hidden' ? 'none' : getComputedStyle(e).display)(term),
      text: window.__ade.screen().includes(%s), focus: term.contains(document.activeElement)});
    if (performance.now() < end) requestAnimationFrame(tick); };
  tick(); return 1; })()""" % json.dumps(FIRST_SCREEN)                      # every frame, in the page
ORANGE = "(k => (window.__ade.state().rows.find((r) => r.key === k) || {}).orange)(%s)" % json.dumps(ASKS)
CARD = "(c => c ? c.kind : null)(window.__ade.state().terminal.card)"        # the card as pushed
GLYPHS = {'"◐"', '"◓"', '"◑"', '"◒"'}                                        # the spinner's glyphs, as CSS writes them


async def slow_checks(person) -> dict:
    """`SLOW` clicked; its frames until its first screen, and the facts some time after the card went."""
    page, seen = person.page, {}                                             # the page; what was found
    await page.eval(WATCH)                                                   # every frame from now
    await click_row(person, SLOW)                                            # a click: attached at once, held
    await until(page, "window.__ade.screen().includes(%s)" % json.dumps(FIRST_SCREEN), 10.0)  # its first screen
    await asyncio.sleep(0.3)                                                 # past the frame that drew it
    frames = await page.eval("window.__loader.splice(0)")                    # what each frame showed
    opened = [f for f in frames if f["kind"] == "attach" and f["alive"] and f["session"] == SLOW]  # the pty open
    under = [f for f in opened if f["card"] == "attaching"]                  # and the card over it
    seen["under"] = len(under)                                               # frames with the loader over the pty
    seen["under_facts"] = [list(t) for t in sorted({(f["drawn"], f["term"], f["text"]) for f in under})]  # drawn
    seen["glyphs"] = sorted({f["spinner"] for f in under})                   # the spinner's glyphs, as drawn
    seen["after"] = await page.eval("[window.__ade.screen().includes(%s), document.getElementById('term')"
                                    ".contains(document.activeElement), %s]" % (json.dumps(FIRST_SCREEN), CARD))
    await person.shot("loader-01-slow-drawn")
    return seen                                                              # for the assertions


async def asks_checks(person) -> dict:
    """`ASKS` clicked: orange while the card covers its pty, then looked at once the widget shows."""
    page, seen = person.page, {}                                             # the page; what was found
    seen["before"] = await page.eval(ORANGE)                                 # a question: «needs you»
    await click_row(person, ASKS)                                            # a click: attached at once, held
    await until(page, "(t => t.kind === 'attach' && t.alive && t.card && t.card.kind === 'attaching')"
                      "(window.__ade.state().terminal)", 10.0)               # the loader over the open pty
    samples = []                                                             # (orange, card) under the loader
    for _ in range(10):                                                      # 2.5 s, more than SEEN_AFTER_S and a poll
        samples.append([await page.eval(ORANGE), await page.eval(CARD)])     # sampled
        await asyncio.sleep(0.25)                                            # a pause
    seen["under"] = samples                                                  # what the list said meanwhile
    await until(page, f"{CARD} === null", 10.0)                              # the bound: the widget, blank
    seen["looked"] = await until(page, f"({ORANGE}) === false && 'calm'", 10.0)  # then looked at
    return seen                                                              # for the assertions


async def checks(person, _app) -> dict:
    """The two rows in turn."""
    await unfolded(person)                                                   # the manager, the focus in the list
    return {"slow": await slow_checks(person), "asks": await asks_checks(person)}


def test_attaching_stays_until_the_first_bytes_and_hides_a_question_until_then(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("loader",), checks)                  # the two held attaches
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    slow, asks = seen["slow"], seen["asks"]                                  # the two cases
    # Catches: an open pty shown as a blank widget before its first bytes.
    assert slow["under"] > 0 and slow["under_facts"] == [[True, "none", False]]  # the card drawn, the widget hidden
    # Catches: a loader drawn with no spinner (a glyph the page does not draw, or none at all).
    assert slow["glyphs"] and set(slow["glyphs"]) <= GLYPHS
    # Catches: the card gone and the screen or the keys not there (the focus lost to the loader).
    assert slow["after"] == [True, True, None]
    # Catches: a question marked as looked at while the card covered its terminal (nobody could read it).
    assert asks["before"] is True and all(orange is True for orange, card in asks["under"] if card == "attaching")
    assert any(card == "attaching" for _, card in asks["under"]) and asks["looked"] == "calm"
