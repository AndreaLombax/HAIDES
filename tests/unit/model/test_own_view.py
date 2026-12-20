"""`model/own.py`: the agent view's claim (`ViewClaim`, `view_claimed`). Against the view's baseline (the last whole
read before it: every key, and those listed with no process), a background row that is not own yet is claimed when
it is new, or was listed stopped and runs now; nothing past the claim's time, nothing with no baseline. Pure: every
expected value is written out here.
"""
from dataclasses import replace                                              # a row turned into a drawn one

from ade.model import own                                                    # under test
from ade.model.own import CLAIM_S, ViewClaim                                 # the claim's time; the view's claim
from ade.model.record import Record                                          # a record with a pending key
from tests.unit.model.test_own import MONO, background, interactive, kept, record  # the own rule's made-up rows

OPEN_VIEW = ViewClaim(frozenset({"0000000a", "0000000b", "sid:x"}), frozenset({"0000000b"}))  # A running, B stopped


def test_a_new_background_row_and_a_stopped_one_running_again_are_claimed():
    # Catches: a session dispatched or resumed from the agent view left elsewhere.
    rows = [background("0000000a", 0xA), background("0000000b", 0xB), background("0000000c", 0xC)]  # B runs; C is new
    assert own.view_claimed(OPEN_VIEW, record(), rows, MONO) == {"0000000b", "0000000c"}


def test_a_row_running_before_the_view_one_still_stopped_and_an_interactive_one_are_not():
    # Catches: every running session of the machine claimed by the view, a stopped one claimed by being listed, or
    # another terminal's session taken for one the view dispatched.
    rows = [background("0000000a", 0xA), background("0000000b", 0xB, pid=None), interactive(0xD)]
    assert own.view_claimed(OPEN_VIEW, record(), rows, MONO) == frozenset()


def test_a_row_that_is_own_already_is_not_named():
    # Catches: an own row (an entry, a pending key, a drawn row) shown as new to the notifications by the view's claim.
    rows = [background("0000000c", 0xC), background("0000000e", None), replace(background("0000000f", 0xF),
                                                                               recorded=True)]
    rec = record(kept(0xC, "background", short="0000000c"))                  # C has an entry
    rec = Record(rec.folder, rec.entries, frozenset({"0000000e"}))           # E is pending
    assert own.view_claimed(OPEN_VIEW, rec, rows, MONO) == frozenset()


def test_the_claim_holds_until_its_time_then_claims_nothing():
    # Catches: a claim that ends at once with the view, or one that never ends.
    ended = replace(OPEN_VIEW, until=MONO + CLAIM_S)                         # the view ended at MONO
    rows = [background("0000000c", 0xC)]                                     # new
    assert own.view_claimed(ended, record(), rows, MONO + CLAIM_S) == {"0000000c"}  # at its last second
    assert own.view_claimed(ended, record(), rows, MONO + CLAIM_S + 1) == frozenset()  # past it


def test_a_claim_with_no_baseline_claims_nothing():
    # Catches: every background session claimed when the view opened with no whole read known (a failed first read).
    rows = [background("0000000a", 0xA), background("0000000c", 0xC)]       # all of them new to an empty baseline
    assert own.view_claimed(ViewClaim(None), record(), rows, MONO) == frozenset()
