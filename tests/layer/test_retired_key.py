"""The retired setting's key: a settings file written by a version that still had the layer's
setting holds its key; it loads, every other value kept and nothing said, and the next save writes the file without
it; any other unknown key keeps today's refusal. This is the one check that writes a settings file holding the key
(an exemption of the guard's rule on the word, by name: the line of `RETIRED_KEY` below).
"""
import pytest                                                                # a refusal

from ade.model.settings import SettingError, Settings, validate             # under test (pure)
from tests.usecases.settings_rig import Settled                              # the service over the fakes

RETIRED_KEY = "companion"                                                    # the retired setting's key, as old files hold it


def test_a_file_with_the_retired_key_loads_with_every_other_value_kept():
    # Catches: a file of an older version refused whole (the person's settings lost at the first start of this one).
    assert validate({RETIRED_KEY: "off", "cap": 2, "size": 15}) == Settings(cap=2, size=15)  # the key dropped
    settled = Settled()                                                      # the service over the fakes
    settled.store.settings = {RETIRED_KEY: "off", "cap": 3, "size": 15}      # as an older version wrote it
    settled.service.load()                                                   # the start's load
    assert (settled.service.get().cap, settled.service.get().size, settled.said()) == (3, 15, [])  # kept, nothing said


def test_the_next_save_writes_the_file_without_it():
    # Catches: the retired key carried over by a save (or a save that loses the values it kept).
    settled = Settled()                                                      # the service over the fakes
    settled.store.settings = {RETIRED_KEY: "auto", "cap": 3}                 # as an older version wrote it
    settled.service.load()                                                   # loaded
    settled.service.set_corners("square")                                    # any change saves the file whole
    assert RETIRED_KEY not in settled.store.settings and settled.store.settings["cap"] == 3  # gone; the rest kept


def test_any_other_unknown_key_is_refused_as_before():
    # Catches: the retired list grown into «drop every unknown key», which would hide a damaged file.
    with pytest.raises(SettingError) as caught:                              # refused
        validate({"colour": "red", RETIRED_KEY: "off"})                      # an unknown key beside the retired one
    assert caught.value.name == "colour"                                     # named
