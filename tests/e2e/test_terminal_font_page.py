"""The terminal's own font at a first start («the default font should be the one claude
code uses», answered «The terminal's own»), in headless Chrome on the fake app with the scene `terminal_font` (GNOME
Terminal's default profile: `Monospace 12`): the first state already holds `Monospace` at 16 px; the settings panel
lists that family first, chosen, under the Font head's note «the terminal's own first»; a family written `Monospace` is
drawn in the system's monospace (a run of text as wide as in `monospace`). No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_terminal_font_page.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import settle                                       # a pause
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
WIDTH = """(f => { const s = document.createElement('span'); s.style.font = `16px ${f}`; s.style.whiteSpace = 'pre';
  s.textContent = 'made-up text drawn in one family, 0123456789'; document.body.append(s);
  const w = s.getBoundingClientRect().width; s.remove(); return w; })"""     # a run's width in a font list


async def checks(person, _app) -> dict:
    """The first state, the settings panel, the widths."""
    page, seen = person.page, {}                                             # the page; what was found
    seen["values"] = await page.eval("(v => [v.font, v.size])(window.__ade.state().settings.values)")
    seen["var"] = await page.eval("window.__ade.state().settings.vars['--font']")
    await unfolded(person)                                                   # the manager
    await page.eval("(document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'settings'})), 1)")
    await until(page, "document.querySelectorAll('.settings-fonts .settings-row').length > 1", 10.0)
    await settle(0.4)
    seen["fonts"] = await page.eval("[...document.querySelectorAll('.settings-fonts .settings-row')].map((r) => "
                                    "[r.textContent, r.classList.contains('chosen')])")
    seen["head"] = await page.eval("[...document.querySelectorAll('.panel-settings .settings-fold .settings-word')]"
                                   ".map((w) => w.textContent).find((w) => w === 'Font') + ' ' + "
                                   "document.querySelector('.settings-font-note').textContent")  # the row, its note
    await person.shot("terminal-font-settings")
    seen["widths"] = [await page.eval(f"{WIDTH}({json.dumps(seen['var'])})"), await page.eval(f"{WIDTH}('monospace')")]
    return seen


def test_a_first_start_takes_the_terminals_own_font(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("terminal_font",), checks)           # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: Hack Nerd Font Mono 13 at a first start although the terminal names its own font.
    assert seen["values"] == ["Monospace", 16] and seen["var"] == '"Monospace", monospace'
    # Catches: the terminal's family not first, not chosen, or the head's note missing.
    assert seen["fonts"][0] == ["Monospace", True] and seen["head"] == "Font the terminal's own first"
    # Catches: `Monospace` drawn in another family than the system's monospace.
    assert abs(seen["widths"][0] - seen["widths"][1]) < 0.01
