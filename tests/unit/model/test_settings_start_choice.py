"""The two closed lists of a start and the person's last choice: the models are Claude Code's four aliases, the
efforts its five levels (the page's `auto` is neither); the last choice is two fields of `Settings`, `None` until a
first start and after a start on auto, declared after `edge_peek` so that `zoom` stays the last field, each read on its
own and checked against its list (the word `auto` is never a stored value). Expected values are written out here.
"""
import pytest                                                                # parametrised refusals

from ade.model.settings import (DEFAULTS, EFFORTS, MODELS, PERSON_ONLY, SettingError, Settings,  # under test
                                validate)


def test_the_two_closed_lists():
    """Four models and five efforts, in the order the panel shows them."""
    # Catches: a full model name or a fifth alias offered, an effort missing, or the lists in another order.
    assert MODELS == ("haiku", "sonnet", "opus", "fable")                    # Claude Code's aliases, low to high
                                                                             # like the efforts
    assert EFFORTS == ("low", "medium", "high", "xhigh", "max")              # its effort levels


def test_none_chosen_at_a_first_start_and_in_a_file_written_before():
    """Nothing stored, or a file of an earlier version: neither value is chosen (no default is chosen for the person)."""
    # Catches: a default model or effort chosen for the person, or an older settings file refused after the fields.
    assert (DEFAULTS.last_model, DEFAULTS.last_effort) == (None, None)       # a first start
    assert (validate({}).last_model, validate({}).last_effort) == (None, None)  # nothing stored
    older = {"palette": "dark", "notify": "needs", "edge_peek": "off", "zoom": 90}  # no last choice in it
    kept = validate(older)                                                   # read as an earlier version wrote it
    assert (kept.last_model, kept.last_effort, kept.edge_peek, kept.zoom) == (None, None, "off", 90)


def test_each_field_is_read_on_its_own():
    """A file holding one of the two holds that one; the other is still not chosen."""
    # Catches: a file with only one of them refused whole, or the missing one filled with a made-up default.
    assert (validate({"last_model": "opus"}).last_model, validate({"last_model": "opus"}).last_effort) == ("opus", None)
    assert (validate({"last_effort": "max"}).last_model, validate({"last_effort": "max"}).last_effort) == (None, "max")
    assert validate({"last_model": None, "last_effort": None}) == DEFAULTS   # null reads as not chosen


@pytest.mark.parametrize("model", ["haiku", "sonnet", "opus", "fable"])
@pytest.mark.parametrize("effort", ["low", "medium", "high", "xhigh", "max"])
def test_every_effort_is_kept_with_every_model(model, effort):
    """Each pair reads back as given: no table of what goes with what."""
    # Catches: a pair refused or changed by the app (what Claude Code refuses, it refuses in its own words).
    kept = validate({"last_model": model, "last_effort": effort})            # stored together
    assert (kept.last_model, kept.last_effort) == (model, effort)            # as given


@pytest.mark.parametrize("name, value", [
    ("last_model", "claude-opus-5"), ("last_model", "Opus"), ("last_model", ""), ("last_model", 1),  # names, types
    ("last_model", True), ("last_model", "default"), ("last_model", "auto"),
    ("last_effort", "ultra"), ("last_effort", "LOW"), ("last_effort", " low"), ("last_effort", 2), ("last_effort", ""),
    ("last_effort", "auto"),
])
def test_a_value_outside_its_list_is_refused_by_its_name(name, value):
    """Anything but one of the list's words (or null) is refused as any bad value is, naming the field."""
    # Catches: a misspelt or full model name kept, then written on the next launch line.
    with pytest.raises(SettingError) as caught:                              # refused
        validate({name: value})                                              # checked
    assert caught.value.name == name                                         # named


def test_declared_after_edge_peek_zoom_still_last_and_no_persons_setting():
    """The two fields come after `edge_peek` and before `zoom`, which stays the last; neither is one of `PERSON_ONLY`
    (no command but a start writes them)."""
    # Catches: zoom no longer last (a caller that builds `Settings` by position shifts), or the last choice made a
    # setting the `setting` command could change.
    assert list(Settings.__dataclass_fields__)[-5:] == ["notify", "edge_peek", "last_model", "last_effort", "zoom"]
    assert not {"last_model", "last_effort"} & PERSON_ONLY                   # never through `setting`
