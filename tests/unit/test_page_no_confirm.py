"""The page asks no question of the browser (`d` hides, pressed twice): no module of `ade/web/js` calls
`window.confirm`, `confirm(`, `alert(` or `prompt(`. A dialog of the browser
freezes the page and every key typed meanwhile; a second press is the page's one way to ask.
"""
import re                                                                    # the calls, by their shape
from pathlib import Path                                                     # the page's modules

JS = Path(__file__).resolve().parents[2] / "ade" / "web" / "js"             # the page's own modules (not `vendor/`)
ASKS = re.compile(r"(?<![\w.$])(?:window\.)?(confirm|alert|prompt)\(")       # a dialog of the browser, called


def test_no_module_of_the_page_asks_a_dialog_of_the_browser():
    # Catches: `js/keys`'s `window.confirm` before Claude Code's delete, or a new one anywhere.
    found = [f"{path.name}:{n}" for path in sorted(JS.glob("*.js"))          # every module of the page
             for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
             if not line.lstrip().startswith(("*", "/*", "//")) and ASKS.search(line.split("//")[0])]  # code only
    assert found == []
