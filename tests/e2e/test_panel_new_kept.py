"""The New panel keeps what was typed when it is asked for again while open, in headless Chrome at 1440×900 on the
fake app with the scene `folders_offer` (four folders in the panel's table). No session is started. The head's `+`
opens the panel; a prompt typed; the table's second folder chosen by a press; the head's `+` pressed again → the
prompt's text whole, the second folder still chosen, the prompt has the keys.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_panel_new_kept.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import press_head, run_pair, unfolded                # the fake app, Chrome; a head press
from tests.e2e.settings_page import click                                    # a real press on an element
from tests.e2e.test_window import frames, until                              # two frames; a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
WORDS = "made-up first prompt, kept"                                         # what the person types
PROMPT = "document.activeElement.id === 'new-first-prompt'"                  # the prompt has the keys
PANEL = """(() => { const p = document.getElementById('new-first-prompt');
  const f = document.querySelector('.panel-new .folders .folder.chosen');
  return {text: p ? p.value : null, folder: f ? f.dataset.path : null, focus: document.activeElement.id}; })()"""
PATHS = "[...document.querySelectorAll('.panel-new .folders .folder')].map((f) => f.dataset.path)"  # the table


async def checks(person, _app) -> dict:
    """`+`, a prompt, the second folder; `+` again."""
    page, seen = person.page, {}                                             # the page; per step
    await unfolded(person)                                                   # the manager
    await press_head(person, ".plus"); await until(page, PROMPT, 5.0)        # the panel, its prompt focused
    await person.type(WORDS)                                                 # the prompt typed
    second = (await page.eval(PATHS))[1]                                     # the table's second folder
    await click(person, f".panel-new .folders .folder[data-path={json.dumps(second)}]")  # chosen by a press
    await until(page, f"(f => f && f.dataset.path === {json.dumps(second)})"
                      "(document.querySelector('.panel-new .folders .folder.chosen'))", 5.0)  # drawn chosen
    seen["second"], seen["before"] = second, await page.eval(PANEL)          # as the person left it
    await press_head(person, ".plus"); await frames(page)                    # asked for again
    seen["after"] = await page.eval(PANEL)                                   # kept, or built again
    return seen


def test_the_new_panel_asked_for_again_keeps_the_prompt_and_the_folder(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("folders_offer",), checks)           # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    kept = {"text": WORDS, "folder": seen["second"], "focus": "new-first-prompt"}  # what the person left
    assert seen["before"] == kept                                            # the setting of the case
    # Catches: the panel built again at a second ask (the typed prompt lost, the first folder chosen again), or the
    # keys left on the `+`.
    assert seen["after"] == kept
