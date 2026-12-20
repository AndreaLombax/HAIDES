"""What the notice's checks share since its manager line moved into the window's top margin: the list folded (the bar
and the key menu's wing hidden, so the session alone), where the notice still stacks up to three lines; in the manager
it draws one line, checked by `test_notice_top`.
"""
from __future__ import annotations

from tests.e2e.pane_page import command                                      # a command as the page sends it
from tests.e2e.test_window import until                                      # a page condition


async def list_folded(page) -> None:
    """Fold the list as a person hides the bar and the menu's wing; return once the window is folded."""
    await command(page, "wing", {"wing": "bar", "shown": False})             # the bar hidden
    await command(page, "wing", {"wing": "menu", "shown": False})            # the key menu's wing hidden
    await until(page, "document.getElementById('app').hasAttribute('data-folded')")  # folded, as the sheets read it
