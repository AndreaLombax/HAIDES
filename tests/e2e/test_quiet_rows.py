"""A resting row says no words (the person: «if "your turn" really needs to stay when it isn't doing nothing and the
grey dot already state that the session isnt doing anything»), in headless Chrome on the fake app with the scene
`dots` at 1440×900: the two rows whose model words are «your turn» (`IDLE`, `DONE`) draw their second line as their
folder alone, with no ` · ` after it, in the list and in the session switcher (opened by ↓ at the start, where the
list is not shown); every other row keeps `folder · words`; the hover still begins «your turn: …». No session is
started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_quiet_rows.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome; the manager
from tests.e2e.switcher_page import blurred, opened                          # the keys on the page; the box drawn
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.dots import APPROVAL, BUSY, DONE, ELSEWHERE, IDLE, STOPPED  # the scene's rows

pytestmark = pytest.mark.browser                                             # collected only with --e2e
FOLDER = "dots"                                                              # every row's folder, by its name
SECOND = """((sel) => Object.fromEntries([...document.querySelectorAll(sel)].filter((e) => e.dataset.key).map((e) =>
  [e.dataset.key, [e.querySelector('.where').innerText.replace(/\\s+/g, ' ').trim(), e.title.split('\\n')[0]]])))"""
                                                                             # each row's second line and hover, by key


async def checks(person, _app) -> dict:
    """The switcher from the start, then the list."""
    page, seen = person.page, {}                                             # page 1; what was found
    await page.viewport(1440, 900)                                           # the drawn window's size
    await until(page, "window.__ade.state().rows.length === 6 && !!document.querySelector('.start-act')", 15.0)
    await blurred(page)                                                      # the keys on the page
    await person.key("ArrowDown"); await opened(page)                        # the switcher, the list not shown
    seen["switcher"] = await page.eval(f"{SECOND}('#app > .switcher .switch-entry')")  # its entries
    await person.shot("quiet-rows-01-switcher")
    await person.key("Escape")                                               # closed
    await unfolded(person)                                                   # the manager
    await until(page, "document.querySelectorAll('#sessions .row').length === 6", 10.0)  # the six rows drawn
    seen["list"] = await page.eval(f"{SECOND}('#sessions .row')")            # its rows
    await person.shot("quiet-rows-02-list")
    return seen                                                              # for the assertions


def test_a_resting_row_draws_its_folder_alone(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("dots",), checks)                    # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    for where in ("list", "switcher"):                                       # both draw the list's rule
        lines = seen[where]                                                  # by key
        # Catches: «your turn» still drawn, or a ` · ` left after the folder with nothing behind it.
        assert lines[IDLE][0] == FOLDER and lines[DONE][0] == FOLDER, (where, lines)
        # Catches: the hover no longer saying what the dot means once the words are gone.
        assert lines[IDLE][1].startswith("your turn: ") and lines[DONE][1] == "your turn: it finished", lines
        # Catches: the words of a row that works, needs the person, ended or runs elsewhere dropped with them.
        assert lines[BUSY][0] == f"{FOLDER} · working" and lines[STOPPED][0] == f"{FOLDER} · stopped", lines
        assert lines[APPROVAL][0].startswith(f"{FOLDER} · needs approval"), lines
    assert seen["list"][ELSEWHERE][0] == f"{FOLDER} · open in another terminal"  # the interactive row's words
