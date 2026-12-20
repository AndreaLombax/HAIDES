"""The setting `key_menu` («a way to hide the bottom menu»): `shown` or `hidden`, `shown` at a first start,
a person's only (changed through the generic command `setting`, as `notify` is), declared right after `poll_hidden_s`
so that the last five fields and `zoom` last stay where four checks of other stages pin them. Expected values are
written out here.
"""
import pytest                                                                # parametrised refusals

from ade.model.settings import DEFAULTS, KEY_MENU, PERSON_ONLY, SettingError, Settings, validate  # under test


def test_the_two_values_and_shown_at_a_first_start():
    """`shown` and `hidden`, in that order; a first start (nothing stored) has the menu `shown`."""
    # Catches: the menu hidden at a first start (the app must be straightforward out of the box), or a third value.
    assert KEY_MENU == ("shown", "hidden")                                   # the closed list
    assert DEFAULTS.key_menu == "shown" and validate({}).key_menu == "shown"  # nothing stored: shown


def test_a_file_written_before_the_field_reads_shown():
    """A settings file of an earlier version (other fields, no `key_menu`) loads with the menu `shown`."""
    # Catches: an older settings file refused, or read as `hidden`, after the field was added.
    older = {"palette": "dark", "notify": "needs", "edge_peek": "off", "zoom": 90}  # no `key_menu` in it
    kept = validate(older)                                                   # loaded
    assert (kept.key_menu, kept.edge_peek, kept.zoom) == ("shown", "off", 90)  # the rest as kept


@pytest.mark.parametrize("value", ["shown", "hidden"])
def test_each_value_is_kept(value):
    """Each value reads back as given."""
    # Catches: a value silently turned into the other one.
    assert validate({"key_menu": value}).key_menu == value                   # as given


@pytest.mark.parametrize("value", ["Shown", "HIDDEN", "on", "off", "", None, True, 0])
def test_any_other_value_is_refused_by_its_name(value):
    """Anything but the two words is refused, naming the setting."""
    # Catches: a misspelt or typed value taken (the page would then show neither choice chosen, and hide nothing).
    with pytest.raises(SettingError) as caught:                              # refused
        validate({"key_menu": value})                                        # checked
    assert caught.value.name == "key_menu"                                   # named


def test_declared_before_notify_and_a_persons_only():
    """The field comes right after `poll_hidden_s`, before `notify`; the last five fields and `zoom` last are unmoved;
    it is a person's only."""
    # Catches: the field declared among the last five (four checks of other stages pin them, and a caller that builds
    # `Settings` by position shifts), or the setting left to any caller (an outside session could hide the person's
    # menu).
    names = list(Settings.__dataclass_fields__)                              # in declaration order
    assert names[names.index("poll_hidden_s") + 1] == "key_menu"             # its place
    assert names[-5:] == ["notify", "edge_peek", "last_model", "last_effort", "zoom"]  # unmoved
    assert "key_menu" in PERSON_ONLY                                         # a person's only


def test_by_name_only_so_a_construction_by_position_keeps_its_meaning():
    """`key_menu` is keyword-only: `Settings(...)` by position (a check builds it so, up to `notify`) still
    gives its twelfth value to `notify`."""
    # Catches: a field declared before `notify` that takes `notify`'s place in a construction by position.
    assert Settings.__dataclass_fields__["key_menu"].kw_only is True         # by name only
    by_place = Settings("dark", "a font", 13, "round", "quiet", None, 60, 5.0, "as_left", 2.0, 10.0, "off")
    assert (by_place.notify, by_place.key_menu) == ("off", "shown")          # the twelfth is `notify`'s
