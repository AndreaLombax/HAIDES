"""`model/driving`: the keys switch, the quiet period and the target of `keys`.
Every instant is a number given here; nothing reads a clock."""
import dataclasses                                                           # one fact changed at a time

import pytest                                                                # tables of cases

from ade.model import driving                                                # under test
from ade.model.driving import Driving, KeysFacts, Outside, PtyKind, Refusal  # the state, the facts, the reasons
from ade.model.view import Tab                                               # the centre's tab

QUIET = 5.0                                                                  # the default quiet period, seconds
T0, WALL0, HOUR = 100.0, 1_800_000_000.0, 3600.0                             # monotonic and wall instants, made up
ON = driving.switch_keys(Driving(), True, T0, WALL0, HOUR)                   # switched on at T0 for an hour
NOW = T0 + 60.0                                                              # a minute later, nobody pressed anything
GOOD = KeysFacts(target="00000001", selected="00000001", attached="00000001", pty=PtyKind.ATTACH, tab=Tab.SESSION,
                 subagent=None, on_screen=True)                              # every fact holds


def test_keys_allowed_when_every_fact_holds():
    """Switch on, outside the quiet period, the selected and attached session, an attach, Session, main, on screen."""
    # Catches: a rule that refuses the one case the switch exists for.
    assert driving.keys_allowed(ON, GOOD, NOW, QUIET) is None                # written


@pytest.mark.parametrize("state, facts, now, reason", [
    (Driving(), GOOD, NOW, Refusal.SWITCH_OFF),                              # never switched on (a fresh start)
    (ON, GOOD, T0 + HOUR, Refusal.SWITCH_OFF),                               # its time is up, to the instant
    (driving.switch_keys(ON, False, NOW, WALL0, HOUR), GOOD, NOW, Refusal.SWITCH_OFF),  # switched off
    (driving.touch(ON, NOW - 1.0, False), GOOD, NOW, Refusal.QUIET),         # the person pressed a second ago
    (ON, dataclasses.replace(GOOD, selected="00000002"), NOW, Refusal.NOT_SELECTED),  # meant for another session
    (ON, dataclasses.replace(GOOD, selected=None), NOW, Refusal.NOT_SELECTED),  # nothing selected
    (ON, dataclasses.replace(GOOD, pty=None, attached=None), NOW, Refusal.NOT_ATTACHED),  # between select and attach
    (ON, dataclasses.replace(GOOD, attached="00000002"), NOW, Refusal.NOT_ATTACHED),  # the pty on another row
    (ON, dataclasses.replace(GOOD, pty=PtyKind.LAUNCH, attached=None), NOW, Refusal.LAUNCH),  # a launch in the pane
    (ON, dataclasses.replace(GOOD, pty=PtyKind.LAUNCH), NOW, Refusal.LAUNCH),  # a launch, whatever row it names
    (ON, dataclasses.replace(GOOD, tab=Tab.DIFF), NOW, Refusal.DIFF_TAB),     # the Diff tab
    (ON, dataclasses.replace(GOOD, subagent="ag1"), NOW, Refusal.SUBAGENT),  # a subagent's transcript shown
    (ON, dataclasses.replace(GOOD, on_screen=False), NOW, Refusal.OFF_SCREEN),  # no page shows the terminal
])
def test_each_refusal(state, facts, now, reason):
    """One failing fact, its own reason."""
    # Catches: keys written with that one fact false (a byte in the wrong terminal), or the wrong reason given.
    assert driving.keys_allowed(state, facts, now, QUIET) is reason          # refused, with the reason


def test_refusals_come_in_the_fixed_order():
    """With every fact failing, the reasons appear in `Refusal`'s order as the facts are put right one by one."""
    # Catches: a later check shadowing an earlier one, so that the reason given is not the first that applies.
    state = driving.touch(Driving(), NOW - 1.0, False)                       # off, and inside the quiet period
    facts = KeysFacts(target="t", selected="s", attached=None, pty=None, tab=Tab.DIFF, subagent="ag", on_screen=False)
    seen = []                                                                # the reasons, in order
    fixes = [                                                                # each puts one fact right
        lambda s, f: (driving.switch_keys(s, True, T0, WALL0, HOUR), f),
        lambda s, f: (dataclasses.replace(s, last_input=None), f),
        lambda s, f: (s, dataclasses.replace(f, selected="t")),
        lambda s, f: (s, dataclasses.replace(f, pty=PtyKind.LAUNCH)),        # a pty now, but a launch
        lambda s, f: (s, dataclasses.replace(f, pty=PtyKind.ATTACH, attached="t")),
        lambda s, f: (s, dataclasses.replace(f, tab=Tab.SHELL)),
        lambda s, f: (s, dataclasses.replace(f, tab=Tab.SESSION)),
        lambda s, f: (s, dataclasses.replace(f, subagent=None)),
        lambda s, f: (s, dataclasses.replace(f, on_screen=True)),
    ]
    for fix in fixes:                                                        # one fact at a time
        seen.append(driving.keys_allowed(state, facts, NOW, QUIET))          # the reason now
        state, facts = fix(state, facts)                                     # that fact put right
    assert seen == list(Refusal)                                             # every reason, in the enum's order
    assert driving.keys_allowed(state, facts, NOW, QUIET) is None            # and then the keys are written


def test_switch_ends_on_time():
    """On until `now + duration`; at that instant it is off; the wall-clock end is kept to show."""
    # Catches: a switch that outlives its end by one tick, or never ends.
    assert (ON.keys_until, ON.keys_until_wall) == (T0 + HOUR, WALL0 + HOUR)  # both clocks
    assert driving.keys_on(ON, T0) and driving.keys_on(ON, T0 + HOUR - 0.001)  # on until its end
    assert not driving.keys_on(ON, T0 + HOUR) and not driving.keys_on(ON, T0 + HOUR + 1)  # off at it, and after
    assert not driving.keys_on(Driving(), T0)                                # off at a fresh start


def test_switch_off_and_switch_for_no_time():
    """Off clears both ends; on for zero or less seconds is off."""
    off = driving.switch_keys(ON, False, NOW, WALL0, HOUR)                   # a person, the time, the last page
    assert (off.keys_until, off.keys_until_wall) == (None, None)             # off
    assert driving.switch_keys(Driving(), True, T0, WALL0, 0).keys_until is None  # no time at all
    again = driving.switch_keys(ON, True, NOW, WALL0 + 60, 600.0)            # switched on again later
    assert (again.keys_until, again.keys_until_wall) == (NOW + 600.0, WALL0 + 660.0)  # from the new instant


@pytest.mark.parametrize("now, quiet", [
    (T0, True), (T0 + 4.999, True), (T0 + QUIET, False), (T0 + 60, False),   # at the press, inside, at its end, after
])
def test_quiet_period_at_its_boundaries(now, quiet):
    """Quiet while the last press is less than `quiet_s` old; at exactly `quiet_s` it is over."""
    # Catches: an off-by-one at the boundary that refuses one instant too long, or accepts one too early.
    assert driving.in_quiet_period(driving.touch(Driving(), T0, False), now, QUIET) is quiet  # written out


def test_quiet_period_without_a_press_and_with_zero():
    """Nobody pressed anything: never quiet. A quiet period of 0 s: never quiet."""
    assert not driving.in_quiet_period(Driving(), T0, QUIET)                 # a fresh start
    assert not driving.in_quiet_period(driving.touch(Driving(), T0, False), T0, 0.0)  # no quiet period at all


def test_needs_reattach_after_any_input():
    """A press in the terminal or a caller's keys: attach again before the next keys; a fresh attach clears it."""
    # Catches: outside keys written into a pane the person may have led elsewhere (agent view, another session).
    assert not driving.needs_reattach(ON)                                    # nothing typed yet
    assert driving.needs_reattach(driving.touch(ON, NOW, True))              # the person typed in the terminal
    assert not driving.needs_reattach(driving.touch(ON, NOW, False))         # a click elsewhere in the window
    assert driving.needs_reattach(driving.touch(driving.touch(ON, NOW, True), NOW + 1, False))  # stays set
    assert driving.needs_reattach(driving.typed(ON))                         # a caller's keys count the same
    assert not driving.needs_reattach(driving.attached(driving.typed(ON)))   # a new attach: clean


def test_touch_clears_the_outside_notice_and_record_sets_it():
    """The notice stays until the person's next press."""
    noticed = driving.record_outside(ON, "select", "made-up text 1", WALL0 + 5)  # an outside `select`
    assert noticed.outside == Outside("select", "made-up text 1", WALL0 + 5)  # shown with its caller
    assert driving.touch(noticed, NOW, False).outside is None                # gone at the next press
    assert driving.touch(noticed, NOW, False).keys_until == ON.keys_until    # the switch is not touched
