"""The pane's view kinds are written twice: as `model.driving.VIEWS` (the backend's `is_view`) and as `VIEW_KINDS` in
`js/pane_views`, which the page reads to draw no row selected and the view's name in the Session tab's place. The two
must name the same kinds, by their wire values."""
import json                                                                  # the page's array, read as JSON
import re                                                                    # the module's text
from pathlib import Path                                                     # the page's folder

from ade.model.driving import VIEWS, PtyKind, is_view                        # the backend's views

PANE_VIEWS = Path(__file__).resolve().parents[2] / "ade" / "web" / "js" / "pane_views.js"  # the page's module


def test_the_page_names_the_backends_view_kinds():
    """`VIEW_KINDS` in `js/pane_views` holds the values of `model.driving.VIEWS`, and nothing else."""
    # Catches: a view kind added on one side only (a login drawn with its row selected, or a session drawn as a view).
    text = PANE_VIEWS.read_text(encoding="utf-8")                            # the module
    found = re.search(r"export const VIEW_KINDS = Object\.freeze\((\[[^\]]*\])\);", text)  # the one array
    assert found is not None and sorted(json.loads(found.group(1))) == sorted(k.value for k in VIEWS)
    assert sorted(k.value for k in VIEWS) == ["agents", "login"]             # as the model states them


def test_is_view_names_the_agent_view_and_the_login_only():
    """`is_view` is True for the two views and False for an attach, a launch and no pty."""
    # Catches: a launch or an attach taken for a view (its row drawn unselected, a poll leaving it open).
    assert [is_view(k) for k in (PtyKind.AGENTS, PtyKind.LOGIN, PtyKind.ATTACH, PtyKind.LAUNCH, None)] == [
        True, True, False, False, False]
