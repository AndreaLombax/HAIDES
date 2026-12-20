"""`SettingsState.folder_dialog`: whether the backend found the system's folder dialog at its start,
pushed with the settings, so that the page draws the browse control only where there is one. Expected values are
written out here, never produced by the code under test.
"""
from ade.model.settings import DEFAULTS                                      # the settings of a first start
from ade.model.state import empty_state, settings_state                      # under test


def test_none_unless_found_at_start():
    # Catches: a browse control drawn before (or without) the start's check, or a found dialog never said.
    assert settings_state(DEFAULTS, None)["folder_dialog"] is False          # not given: none
    assert settings_state(DEFAULTS, None, (), True)["folder_dialog"] is True  # found
    assert settings_state(DEFAULTS, None, folder_dialog=False)["folder_dialog"] is False
    assert empty_state()["settings"]["folder_dialog"] is False               # a backend that has read nothing
