"""`model/pane.after_attach`: while an
attach's pty is open, the card `attaching` stays until the pty's first bytes were given to the pages, or until 3 s
passed with none; any other card, and none, is kept. Every expected value is written out here.
"""
import pytest                                                                # a table of cases

from ade.model import pane                                                   # under test

ATTACHING = pane.card(pane.ATTACHING)                                        # «Attaching…»
ASLEEP = pane.card(pane.ASLEEP)                                              # another card


@pytest.mark.parametrize("card, given, waited, kept", [
    (ATTACHING, False, 0.0, True),                                           # just opened, nothing written
    (ATTACHING, False, 2.99, True),                                          # under the bound
    (ATTACHING, True, 0.0, False),                                           # its first bytes: gone
    (ATTACHING, False, 3.0, False),                                          # silent 3 s: the widget anyway
    (ASLEEP, True, 5.0, True),                                               # not the loader: kept
])
def test_the_loader_goes_at_the_first_bytes_or_after_three_seconds(card, given, waited, kept):
    # Catches: a loader that never ends on a silent attach, one that ends before any byte, or a rule that takes
    # another card away.
    assert pane.LOADER_MAX_S == 3.0                                          # the bound, three seconds
    assert pane.after_attach(card, given, waited) == (card if kept else None)


def test_no_card_stays_none():
    # Catches: a card made up where the pane had none (an ended attach says so in its note).
    assert pane.after_attach(None, True, 9.0) is None and pane.after_attach(None, False, 0.0) is None
