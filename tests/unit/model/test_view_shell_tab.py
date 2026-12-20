"""`model/view`: the Shell tab, third in the centre's tabs, taken in turn by the `tab` key and kept by the layout."""
from ade.model import view                                                   # under test
from ade.model.view import Tab, View                                         # the tabs, the view


def test_the_tab_key_takes_the_tabs_in_turn_and_shell_returns_to_session():
    """With no tab named: Session, Diff, Shell, then Session again."""
    # Catches: a key that skips the Shell tab (Session and Diff only), or one that never leaves it.
    seen, at = [], View()                                                    # the home view: Session
    for _ in range(4):                                                       # four presses
        at = view.set_tab(at)                                                # the `tab` key
        seen.append(at.tab)                                                  # the tab after it
    assert seen == [Tab.DIFF, Tab.SHELL, Tab.SESSION, Tab.DIFF]              # in turn, Shell back to Session


def test_the_shell_tab_named_is_shown_with_the_centre():
    """`shell` named, by member or by a command's string: the Shell tab, and the centre shown beside a file."""
    # Catches: the value refused, or a Shell tab asked for while the file is alone and never seen.
    alone = View(file="a.py", centre=False)                                  # the file alone
    assert view.set_tab(alone, "shell") == View(file="a.py", centre=True, tab=Tab.SHELL)  # the centre back
    assert view.set_tab(View(), Tab.SHELL).tab is Tab.SHELL                  # by member
    assert Tab("shell") is Tab.SHELL and Tab.SHELL.value == "shell"          # the command's value


def test_a_kept_shell_tab_returns_at_a_start():
    """The layout keeps `shell` and gives it back; an unknown tab still reads as Session."""
    # Catches: a Shell tab left at the end of a run read back as Session, or written as something else.
    kept = view.to_layout(View(selected="a", tab=Tab.SHELL))                 # what a stop writes
    assert kept["tab"] == "shell"                                            # as its value
    assert view.from_layout(kept).tab is Tab.SHELL                           # read back
    assert view.from_layout({"tab": "shells"}).tab is Tab.SESSION            # a name this version does not know
