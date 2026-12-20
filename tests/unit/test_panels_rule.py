"""One rule for the panels: every command a person sends to
look at something else goes through `js/panels.js`, which closes the open panel first. Read from the page's modules,
so that the list cannot go stale unseen: outside `js/panels.js` and `js/terminal.js` (hidden while a panel is open)
no module sends one of those names itself.
"""
import re                                                                    # the modules are text
from pathlib import Path                                                     # the page's folder

JS = Path(__file__).resolve().parents[2] / "ade" / "web" / "js"              # the page's modules
LEAVING = ("select", "open-file", "tab", "show-subagent", "fold", "unfold", "centre",
           "next-waiting")                                                   # the closed list, written out
SENT = re.compile(r"""sendCommand\(\s*["']([\w-]+)["']""")                    # a literal name sent
SET = re.compile(r"export const LEAVING = new Set\(\[([^\]]*)\]\)")           # the exported set, as written


def sent_by(path: Path) -> list:
    """The literal command names one module sends."""
    return SENT.findall(path.read_text(encoding="utf-8"))                    # in order


def test_no_module_but_panels_and_terminal_sends_a_leaving_command():
    # Catches: a new call site that sends `select`, `open-file`, `tab`, `show-subagent`, `fold`, `unfold`, `centre`
    # or `next-waiting` past the rule, so that a panel stays open over what the person asked to look at.
    found = {p.name: [n for n in sent_by(p) if n in LEAVING] for p in sorted(JS.glob("*.js"))
             if p.name not in ("panels.js", "terminal.js")}                  # every other module
    assert {name: names for name, names in found.items() if names} == {}


def test_panels_sends_each_leaving_name_and_exports_the_same_set():
    # Catches: a sender missing from `js/panels.js`, or the exported set (which `js/keys` reads for the key map's
    # names) differing from the senders.
    assert sorted(set(sent_by(JS / "panels.js"))) == sorted(LEAVING)         # one sender per name, no other
    listed = SET.search((JS / "panels.js").read_text(encoding="utf-8"))      # the exported set
    assert listed and sorted(re.findall(r'"([\w-]+)"', listed.group(1))) == sorted(LEAVING)


def test_the_terminal_keeps_its_two_sites_and_keys_reads_the_set():
    # Catches: `js/terminal.js` edited (it is never touched here: Esc stays the session's), or `js/keys` running a
    # key map's leaving name without closing the panel.
    assert sent_by(JS / "terminal.js") == ["unfold", "select", "redraw"]     # the chord; a note's two clicks
    keys = (JS / "keys.js").read_text(encoding="utf-8")                      # the key map's module
    assert "LEAVING.has(value)" in keys and "closeOpen(" in keys             # the set read; the panel closed first
