"""The view's two values of the shell: whether the drawer is shown and its height, their pure
transitions, the layout that keeps them, the state that pushes them; and the program `Env.shell_program` picks.
"""
import pwd                                                                   # the account's shell, replaced

from ade.adapters.env import Env                                             # the one reader of the environment
from ade.model.view import (MIN_HEIGHT, View, Widths, from_layout, select, set_shell, set_shell_height,  # the view
                            set_widths, to_layout)
from ade.model.view_state import view_state                                  # the view as JSON


def test_the_drawer_is_shown_hidden_or_toggled_and_kept_through_a_selection():
    # Catches: `shell` dropped by a selection or a width, or a toggle that does not toggle.
    view = set_shell(View(), True)                                           # shown
    assert view.shell is True and set_shell(view, None).shell is False       # toggled
    assert set_shell(view, False).shell is False and set_shell(View(), None).shell is True  # hidden; toggled
    assert select(view, "00000001").shell is False                           # a session never picked: closed
    assert set_widths(view, 300, 400).shell is True                          # a width keeps it


def test_the_height_is_kept_raised_to_its_floor_and_never_by_set_widths():
    # Catches: a height below its floor kept, `set_widths` (frozen) changing the height, or None changing it.
    view = set_shell_height(View(), 300)                                     # dragged
    assert view.widths == Widths(None, None, 300)                            # kept beside the two widths
    assert set_shell_height(view, 10).widths.shell == MIN_HEIGHT == 60       # raised to the floor
    assert set_shell_height(view, None).widths.shell == 300                  # None leaves it
    assert set_widths(view, 500).widths == Widths(500, None, 300)            # the bar's width; the height stays


def test_the_layout_keeps_both_and_an_old_layout_reads_without_them():
    # Catches: the drawer or its height lost at a restart, or an old `layout.json` refused.
    view = set_shell_height(set_shell(View(), True), 320)                    # shown, dragged
    kept = to_layout(view)                                                   # as written
    assert kept["shell"] is True and kept["widths"] == {"bar": None, "file": None, "shell": 320}
    assert from_layout(kept) == view                                         # read back the same
    assert from_layout({"widths": {"bar": 300}}).shell is False              # an old file: hidden
    assert from_layout({"widths": {"shell": "tall"}, "shell": "yes"}) == View()  # another shape: the defaults
    assert from_layout({"widths": {"shell": 12}}).widths.shell == 60         # raised to the floor


def test_the_state_pushes_both():
    # Catches: the page never told the drawer's state or its height.
    pushed = view_state(set_shell_height(set_shell(View(), True), 280))      # as JSON
    assert pushed["shell"] is True and pushed["widths"] == {"bar": None, "file": None, "shell": 280}


def test_the_program_is_shell_when_absolute_else_the_accounts_else_bin_sh(monkeypatch):
    # Catches: a relative `$SHELL` run from the app's folder, or no fallback when the account names no shell.
    class Account:                                                           # a password entry
        def __init__(self, shell):                                           # its shell field
            self.pw_shell, self.pw_dir = shell, "/home/made-up"              # as the database gives it
    monkeypatch.setattr(pwd, "getpwuid", lambda uid: Account("/usr/bin/made-up-account-shell"))  # the account's
    assert Env({"SHELL": "/usr/bin/made-up-shell"}).shell_program() == "/usr/bin/made-up-shell"  # absolute
    assert Env({"SHELL": "made-up-shell"}).shell_program() == "/usr/bin/made-up-account-shell"  # relative: the account's
    assert Env({}).shell_program() == "/usr/bin/made-up-account-shell"       # unset: the account's
    monkeypatch.setattr(pwd, "getpwuid", lambda uid: Account(""))            # the account names none
    assert Env({"SHELL": ""}).shell_program() == "/bin/sh"                   # the last resort
