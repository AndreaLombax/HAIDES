"""The first start takes the palette `haides`; a settings file already saved keeps its own (every save writes the whole
file, so a choice cannot be told from a save: no migration); the theme list's first row is `haides`. Expected values
written out here.
"""
from tests.usecases.settings_rig import Settled                              # the service over the fakes


def test_nothing_stored_gives_haides():
    """A first start: `haides` chosen, its roles pushed, nothing failed, the terminal's ground and cursor."""
    # Catches: a first start still on `dark`, the accent missing from the page's variables, or a terminal drawn on
    # another ground than the window's.
    s = Settled()                                                            # nothing stored
    s.service.load()                                                         # at start
    vars_ = s.settings["vars"]                                               # the page's variables
    assert s.settings["values"]["palette"] == "haides" and s.settings["kind"] == "dark"
    assert (vars_["--ground"], vars_["--accent"], vars_["--red"]) == ("#20282a", "#10b8b8", "#f7737f")
    assert s.settings["failed_roles"] == [] and s.said() == []               # every role reads; nothing said
    assert (s.settings["ansi"]["background"], s.settings["ansi"]["cursor"]) == ("#20282a", "#10b8b8")


def test_a_stored_dark_is_kept():
    """A settings file that names `dark` keeps it."""
    # Catches: the person's own app moved to the new default behind their back.
    s = Settled()                                                            # the store
    s.store.settings = {"palette": "dark"}                                   # saved before
    s.service.load()                                                         # at start
    assert s.settings["values"]["palette"] == "dark" and s.settings["vars"]["--ground"] == "#272822"
    assert s.said() == []                                                    # nothing to say


def test_haides_is_the_theme_lists_first_row():
    """`themes()[0]`, as the settings panel draws it."""
    # Catches: the identity's palette listed last, without its note, or with swatches of another palette.
    s = Settled()                                                            # nothing stored
    s.service.load()                                                         # at start
    assert s.service.themes()[0] == {
        "name": "haides", "kind": "dark", "builtin": True, "note": "Ink and teal flame", "ground": "#20282a",
        "swatches": ["#b49af2", "#7ea6f0", "#8cc265", "#e6c560", "#ff8f3f", "#f7737f"], "failed": [],
        "problem": None}
    assert [t["name"] for t in s.service.themes()[:4]] == ["haides", "haides-light", "dark", "light"]
