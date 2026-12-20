"""`model/settings.poll_interval`: the list's
poll interval from the settings' values as pushed and whether a window is visible: the visible interval while one is
visible or while the setting `notify` is not `off`; the hidden interval only while hidden with `notify` `off`. A value
the state does not carry yet takes its default (2 s, 10 s, `all`). Every expected value is written out here.
"""
import pytest                                                                # a table of cases

from ade.model import settings                                               # under test

VALUES = {"poll_visible_s": 1.5, "poll_hidden_s": 7.0}                       # made-up intervals, apart from the defaults


@pytest.mark.parametrize("notify, visible, seconds", [
    ("off", True, 1.5),                                                      # visible: the visible interval
    ("all", True, 1.5),                                                      # (whatever the setting)
    ("off", False, 7.0),                                                     # hidden with notifications off: slow
    ("all", False, 1.5),                                                     # hidden, notifications on: as visible
    ("needs", False, 1.5),                                                   # «needs you» only is on too
])
def test_the_interval_by_visibility_and_notify(notify, visible, seconds):
    # Catches: a hidden window read slowly while notifications are on (a bubble up to 10 s late), or a hidden
    # window read fast with them off (the cost the slow interval exists to spare).
    assert settings.poll_interval({**VALUES, "notify": notify}, visible) == seconds


def test_values_not_pushed_yet_take_their_defaults():
    # Catches: a page that comes before the settings' first push (an empty `values`) read at no interval, or read
    # as if `notify` were off.
    assert (settings.poll_interval({}, True), settings.poll_interval({}, False)) == (2.0, 2.0)
    assert settings.poll_interval({"notify": "off"}, False) == 10.0
