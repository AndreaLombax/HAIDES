"""Zoom («everything scales»): one setting, 50 % to 200 % in steps of 10, the last
field of `Settings`; the next step up or down held in the range; the terminal's font drawn at size × zoom; the factor
reaching the page as the plain number `--zoom`, `--size` staying the setting. Expected values are written out here.
"""
import pytest                                                                # tables of cases

from ade.model import palette                                                # the page's variables
from ade.model.settings import (DEFAULTS, PERSON_ONLY, ZOOM_MAX, ZOOM_MIN, ZOOM_STEP, SettingError,  # under test
                                Settings, drawn_size, validate, zoom_step)
from ade.model.state import settings_state                                   # what the page takes


def test_zoom_is_the_last_setting_at_100_and_anyone_may_change_it():
    # Catches: a field placed where a test that builds `Settings` by position would shift, a default other than
    # 100 %, or zoom made a person-only setting (an outside caller may zoom).
    assert (ZOOM_MIN, ZOOM_MAX, ZOOM_STEP) == (50, 200, 10)
    assert list(Settings.__dataclass_fields__)[-1] == "zoom" and DEFAULTS.zoom == 100
    assert "zoom" not in PERSON_ONLY


@pytest.mark.parametrize("value", [50, 75, 115, 200])
def test_a_whole_number_in_the_range_is_kept(value):
    # Catches: a value of the range refused, or one that is not a step refused (a kept 115 % is still the person's).
    assert validate({"zoom": value}).zoom == value


@pytest.mark.parametrize("value, reason", [(49, "must be from 50 to 200, not 49"), (201, "must be from 50 to 200, not 201"),
                                           (1.5, "not a whole number: 1.5"), ("120", "not a whole number: '120'"),
                                           (True, "not a whole number: True")])
def test_a_value_outside_the_range_or_not_whole_is_refused(value, reason):
    # Catches: a zoom of 0 % or 1,000 % (an unusable window), or a fraction, accepted.
    with pytest.raises(SettingError) as refused:                             # refused, named
        validate({"zoom": value})                                            # a stored value
    assert str(refused.value) == f"zoom: {reason}"


@pytest.mark.parametrize("zoom, direction, after", [(100, 1, 110), (100, -1, 90), (115, 1, 120), (115, -1, 110),
                                                    (200, 1, 200), (195, 1, 200), (50, -1, 50), (55, -1, 50),
                                                    (110, -1, 100)])
def test_zoom_step_goes_to_the_next_multiple_held_in_the_range(zoom, direction, after):
    # Catches: a step from 115 that lands on 125 (off the scale), or one that leaves the range at either end.
    assert zoom_step(zoom, direction) == after


@pytest.mark.parametrize("size, zoom, px", [(13, 100, 13.0), (13, 150, 19.5), (13, 80, 10.4), (13, 110, 14.3),
                                            (13, 133, 17.29), (9, 50, 4.5), (24, 200, 48.0)])
def test_drawn_size_is_the_size_times_the_zoom_to_two_decimals(size, zoom, px):
    # Catches: the terminal's font left at the setting's size while the page scales (its grid would not follow).
    assert drawn_size(Settings(size=size, zoom=zoom)) == px


def test_the_page_gets_the_factor_and_the_drawn_size():
    # Catches: `--size` changed by the zoom (the text would scale twice), or the factor missing from the page.
    dark = palette.from_file(palette.BUILTIN["dark"])                        # a built-in palette
    vars_ = palette.style_vars(dark, Settings(zoom=150))                     # the page's variables
    assert vars_["--zoom"] == "1.5" and vars_["--size"] == "13px"            # the factor; the setting as it is
    assert palette.style_vars(dark, Settings())["--zoom"] == "1" and palette.style_vars(dark, Settings(zoom=80))["--zoom"] == "0.8"
    assert settings_state(Settings(zoom=150), dark)["drawn_px"] == 19.5      # the widget's font
    assert settings_state(Settings(), None)["drawn_px"] == 13.0              # before a palette, too
