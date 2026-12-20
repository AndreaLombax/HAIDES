"""The page's own narrow rules are written twice: as named constants in `model/settings` and in `js/layout`,
which decides them from the window's width alone. The two must say the same widths."""
import re                                                                    # the module's text
from pathlib import Path                                                     # the page's folder

from ade.model.settings import BAR_HIDDEN_PX, FILE_TAKES_CENTRE_PX           # the model's widths

LAYOUT = Path(__file__).resolve().parents[2] / "ade" / "web" / "js" / "layout.js"  # the page's module


def test_the_page_uses_the_models_narrow_widths():
    """`FILE_TAKES_CENTRE_PX` and `BAR_HIDDEN_PX` in `js/layout` equal `model.settings`'s."""
    # Catches: one side changed without the other, so a window hides the bar at another width than documented.
    text = LAYOUT.read_text(encoding="utf-8")                                # the module
    found = dict(re.findall(r"const (FILE_TAKES_CENTRE_PX|BAR_HIDDEN_PX) = (\d+);", text))  # name → px
    assert found == {"FILE_TAKES_CENTRE_PX": str(FILE_TAKES_CENTRE_PX), "BAR_HIDDEN_PX": str(BAR_HIDDEN_PX)}
    assert (FILE_TAKES_CENTRE_PX, BAR_HIDDEN_PX) == (1100, 700)              # as the model states them
