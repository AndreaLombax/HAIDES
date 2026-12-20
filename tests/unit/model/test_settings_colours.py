"""The setting `colours` («Coloured labels»: «a checkbox in the
setting to activate the colours as they are today just as a cosmetic»): `quiet` or `coloured`, `quiet` at a first
start; declared right after `corners`, the last five fields where they were; any caller's, as `corners` is. Expected
values are written out here.
"""
import pytest                                                                # parametrised refusals

from ade.model.settings import COLOURS, DEFAULTS, PERSON_ONLY, SettingError, Settings, validate  # under test


def test_the_two_values_and_quiet_at_a_first_start():
    """`quiet` and `coloured`, in that order; a first start (nothing stored) is quiet."""
    # Catches: the coloured labels at a first start (the person chose the quiet ones), or a third value.
    assert COLOURS == ("quiet", "coloured")                                  # the closed list
    assert DEFAULTS.colours == "quiet" and validate({}).colours == "quiet"   # nothing stored: quiet


def test_a_file_written_before_the_field_reads_quiet():
    """A settings file of an earlier version (no `colours` in it) loads quiet, the rest as kept."""
    # Catches: an older settings file refused after the field was added (the whole file would fall to the defaults).
    older = {"palette": "dark", "corners": "round", "edge_peek": "off", "zoom": 90}  # no `colours`
    assert (validate(older).colours, validate(older).corners, validate(older).zoom) == ("quiet", "round", 90)


@pytest.mark.parametrize("value", ["quiet", "coloured"])
def test_each_value_is_kept(value):
    """Each value reads back as given."""
    # Catches: a value silently turned into the other one.
    assert validate({"colours": value}).colours == value                     # as given


@pytest.mark.parametrize("value", ["Quiet", "colored", "on", "", None, True, 1])
def test_any_other_value_is_refused_by_its_name(value):
    """Anything but the two words is refused, naming the setting."""
    # Catches: a misspelt value taken (the page would then draw neither look's rules).
    with pytest.raises(SettingError) as caught:                              # refused
        validate({"colours": value})                                         # checked
    assert caught.value.name == "colours"                                    # named


def test_declared_right_after_corners_the_last_five_unmoved_and_anyones():
    """The field comes right after `corners`; the last five fields stay where they were; not a person's only."""
    # Catches: a field order that moves the last five (callers and tests build `Settings` by them), or the setting
    # made a person's only (it is a cosmetic, changed as `corners` is).
    names = list(Settings.__dataclass_fields__)                              # in declaration order
    assert names[names.index("corners") + 1] == "colours"                    # right after corners
    assert names[-5:] == ["notify", "edge_peek", "last_model", "last_effort", "zoom"]  # unmoved
    assert "colours" not in PERSON_ONLY                                      # any caller's
