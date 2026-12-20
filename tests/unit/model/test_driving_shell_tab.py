"""`model/driving`: outside keys refused on the Shell tab with its own reason, the Diff tab's kept."""
import dataclasses                                                           # one fact changed at a time

from ade.model import driving                                                # under test
from ade.model.driving import Driving, KeysFacts, PtyKind, Refusal           # the state, the facts, the reasons
from ade.model.view import Tab                                               # the centre's tab

QUIET, T0, WALL0, HOUR = 5.0, 100.0, 1_800_000_000.0, 3600.0                 # made-up instants, as test_driving's
ON = driving.switch_keys(Driving(), True, T0, WALL0, HOUR)                   # switched on at T0 for an hour
NOW = T0 + 60.0                                                              # a minute later, nobody pressed anything
GOOD = KeysFacts(target="00000001", selected="00000001", attached="00000001", pty=PtyKind.ATTACH, tab=Tab.SESSION,
                 subagent=None, on_screen=True)                              # every fact holds


def test_the_shell_tab_refuses_outside_keys_in_its_own_words():
    """The Shell tab shown: `SHELL_TAB`, «the Shell tab is shown»; the Diff tab still says its own."""
    # Catches: keys written into the session while a shell covers its terminal, or the Diff tab's reason given for it.
    on_shell = driving.keys_allowed(ON, dataclasses.replace(GOOD, tab=Tab.SHELL), NOW, QUIET)  # the Shell tab
    on_diff = driving.keys_allowed(ON, dataclasses.replace(GOOD, tab=Tab.DIFF), NOW, QUIET)    # the Diff tab
    assert (on_shell, on_shell.value) == (Refusal.SHELL_TAB, "the Shell tab is shown")
    assert (on_diff, on_diff.value) == (Refusal.DIFF_TAB, "the Diff tab is shown")
    assert driving.keys_allowed(ON, GOOD, NOW, QUIET) is None                # the Session tab: written


def test_the_shell_tabs_reason_comes_right_after_the_diff_tabs():
    """In `Refusal`'s order, the one the checks follow: the Shell tab's right after the Diff tab's."""
    # Catches: the new reason declared elsewhere in the enum, which would shift the order the callers read.
    names = [r.name for r in Refusal]                                        # the declared order
    assert names[names.index("DIFF_TAB") + 1] == "SHELL_TAB"                 # right after
