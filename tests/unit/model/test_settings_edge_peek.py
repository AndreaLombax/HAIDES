"""The setting `edge_peek` (the edge peek): `on` or `off`, `on` at a first start, declared right after
`notify` so that `zoom` stays the last field; any caller's, as `corners` is. Expected values are written out here.
"""
import pytest                                                                # parametrised refusals

from ade.model.settings import DEFAULTS, EDGE_PEEK, PERSON_ONLY, SettingError, Settings, validate  # under test


def test_the_two_values_and_on_at_a_first_start():
    """`on` and `off`, in that order; a first start (nothing stored) has it `on`."""
    # Catches: the peek off at a first start (the person asked for it on by default), or a third value.
    assert EDGE_PEEK == ("on", "off")                                        # the closed list
    assert DEFAULTS.edge_peek == "on" and validate({}).edge_peek == "on"     # nothing stored: on


def test_a_file_written_before_the_field_reads_on():
    """A settings file of an earlier version (every other field, no `edge_peek`) loads with the peek `on`."""
    # Catches: an older settings file refused, or read as `off`, after the field was added.
    older = {"palette": "dark", "corners": "round", "notify": "needs", "zoom": 90}  # no `edge_peek` in it
    assert validate(older).edge_peek == "on" and validate(older).zoom == 90  # the rest as kept


@pytest.mark.parametrize("value", ["on", "off"])
def test_each_value_is_kept(value):
    """Each value reads back as given."""
    # Catches: a value silently turned into the other one.
    assert validate({"edge_peek": value}).edge_peek == value                 # as given


@pytest.mark.parametrize("value", ["On", "OFF", "yes", "", None, True, 1])
def test_any_other_value_is_refused_by_its_name(value):
    """Anything but the two words is refused, naming the setting."""
    # Catches: a misspelt or typed value taken (the page would then show neither choice inverse).
    with pytest.raises(SettingError) as caught:                              # refused
        validate({"edge_peek": value})                                       # checked
    assert caught.value.name == "edge_peek"                                  # named


def test_declared_right_after_notify_zoom_still_last_and_anyones():
    """The field comes right after `notify` and before `zoom`, which stays the last; it is not a person's only."""
    # Catches: zoom no longer last (a test or a caller that builds `Settings` by position shifts), or the setting made
    # a person's only (it is changed as `corners` is, by any caller).
    assert list(Settings.__dataclass_fields__)[-5:] == ["notify", "edge_peek", "last_model", "last_effort", "zoom"]
    assert "edge_peek" not in PERSON_ONLY                                    # any caller's
