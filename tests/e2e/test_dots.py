"""The dot of three colours that explains itself (the person: «agreed on those colour, but need
explanation or hovering»), in headless Chrome on the fake app with the scene `dots`: each row's words, its dot's glyph
and computed colour (the role's; an idle dot quieter, `dim` at 55 %, its name in `dim` as before), the first line of
its hover in words, and the list's order (by the first start, newest first); a session interrupted with Esc
(`working`, `idle`, a pid) reads «your turn», dim. No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_dots.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.native_page import NOT_ABOVE                                  # a row not scrolled out above its list
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.test_look import ROLE                                         # a role variable as the page draws it
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.dots import APPROVAL, BUSY, DONE, ELSEWHERE, IDLE, STOPPED  # the scene's rows

pytestmark = pytest.mark.browser                                             # collected only with --e2e
ROWS = """[...document.querySelectorAll('#sessions .row')].filter(NOT_ABOVE).map((e) => {
  const dot = e.querySelector('.dot'), name = e.querySelector('.name');
  return {key: e.dataset.key, words: e.querySelector('.words').textContent, glyph: dot.textContent,
          colour: getComputedStyle(dot).color, name: getComputedStyle(name).color, hint: e.title.split('\\n')[0],
          raw: e.title.split('\\n')[1]}; })""".replace("NOT_ABOVE", NOT_ABOVE)  # each row in view or below, in order
NEED = "document.querySelector('#sessions .label-need').textContent"         # «n need you»
QUIET = ("(() => { const d = document.createElement('div'); d.style.color = 'color-mix(in srgb, var(--dim) 55%, "
         "transparent)'; document.body.append(d); const v = getComputedStyle(d).color; d.remove(); return v; })()")
                                                                             # an idle dot's tone: `dim` at 55 %


async def checks(person, _app) -> dict:
    """The six rows drawn, read once; «n need you»; the roles' colours."""
    page, seen = person.page, {}                                             # the page; what was found
    await unfolded(person)                                                   # the manager, nothing selected
    await until(page, "document.querySelectorAll('#sessions .row').length === 6", 10.0)  # the six rows drawn
    seen["rows"] = await page.eval(ROWS)                                     # as drawn
    seen["need"] = await page.eval(NEED)                                     # the head's box
    seen["roles"] = {name: await page.eval(f"{ROLE}({name!r})") for name in ("orange", "accent", "dim", "text")}
    seen["roles"]["quiet"] = await page.eval(QUIET)                          # the idle dots' quieter tone
    await person.shot("dots-01-the-list")
    return seen                                                              # for the assertions


def test_each_dot_its_words_its_colour_and_its_hover(tmp_path, request):
    """One row of each kind; nothing selected, so that every dot is drawn in its own role."""
    seen = run_pair(tmp_path, request, ("dots",), checks)                    # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    role, rows = seen["roles"], {r["key"]: r for r in seen["rows"]}          # the roles; the rows by key
    # Catches: rows drawn in another order than their first starts, newest first (rows never move).
    assert [r["key"] for r in seen["rows"]] == [APPROVAL, BUSY, IDLE, DONE, STOPPED, ELSEWHERE]
    # Catches: the words, the dot or its colour decided by the page, a fourth tone (the text colour), an idle dot as
    # bright as a working one (the person: «i need to look carefully to understand if they're working or not»), or a
    # dot that does not say in its hover what it means (the person's remark).
    expected = {
        APPROVAL: ("needs approval", "●", role["orange"], "needs you: a permission prompt is waiting"),
        BUSY: ("working", "●", role["accent"], "working"),
        IDLE: ("", "●", role["quiet"], "your turn: nothing is running (interrupted, or just woken)"),  # at rest:
        DONE: ("", "●", role["quiet"], "your turn: it finished"),            # no words, the hover says it
        STOPPED: ("stopped", "●", role["quiet"], "stopped: not running"),
        ELSEWHERE: ("open in another terminal", "○", role["quiet"], "open in another terminal"),
    }
    assert {k: (r["words"], r["glyph"], r["colour"], r["hint"]) for k, r in rows.items()} == expected
    # Catches: the raw line (state · status · waitingFor) lost from the hover under the words.
    assert rows[IDLE]["raw"] == "state: working · status: idle · waitingFor: —"
    # Catches: «needs you» counting a row that does not need the person.
    assert seen["need"] == "1 needs you"
    # Catches: the dimmed name of a row that is not running lost (it stays as it was).
    assert rows[STOPPED]["name"] == role["dim"] and rows[BUSY]["name"] == role["text"]
