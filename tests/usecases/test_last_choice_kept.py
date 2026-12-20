"""The person's last choice of a model and an effort through the settings service: kept whole in the
settings file, read back at the next start, pushed with the two lists; never written while the settings file has a
load problem pending (a write is whole and would put the defaults over the person's file); no command but a start
writes it. Expected values are written out here.
"""
import pytest                                                                # refusals

from ade.adapters.settings_store import StoreError                           # a save that fails
from ade.model.settings import SettingError                                  # the model's refusal
from tests.fakes.settings_store import FakeSettingsStore                     # files in memory
from tests.usecases.settings_rig import DamagedStore, Settled                # the service over the fakes

MODELS = ["haiku", "sonnet", "opus", "fable"]                                # the list the state pushes, low to high
EFFORTS = ["low", "medium", "high", "xhigh", "max"]                          # the other one


def loaded(store=None, **stored) -> Settled:
    """The service over `store` (a fresh one by default) holding `stored` as `settings.json`, loaded as at start."""
    s = Settled(store)                                                       # the fakes
    if stored:                                                               # what was kept
        s.store.settings = dict(stored)                                      # as a file
    s.service.load()                                                         # at start
    return s                                                                 # ready


class FailingSave(FakeSettingsStore):
    """A store whose next save fails as the real one does on a full disk."""

    def save_settings(self, data) -> None:
        """Raises with the store's kind of words."""
        raise StoreError("/made-up/config/ade/settings.json: cannot be written: No space left on device")


def test_a_first_start_pushes_the_two_lists_and_nothing_chosen():
    """Nothing stored: the lists in the state, and neither value chosen."""
    # Catches: a page left without the lists (it would have to hold them), or a value chosen for the person.
    s = loaded()                                                             # a first start
    assert (s.settings["models"], s.settings["efforts"]) == (MODELS, EFFORTS)  # pushed with the settings
    assert (s.settings["values"]["last_model"], s.settings["values"]["last_effort"]) == (None, None)


def test_kept_whole_read_back_at_the_next_start_and_pushed():
    """`opus`, `high`: saved in the settings file beside every other value, pushed, and read back by a new start."""
    # Catches: a last choice pushed but not kept (lost at a restart of the app), kept but not pushed, or a write
    # that drops the other settings.
    s = loaded(corners="round", edge_peek="off")                             # other values kept before
    s.service.keep_last_choice("opus", "high")                               # a start from the panel worked
    kept = s.store.settings                                                  # the file
    assert (kept["last_model"], kept["last_effort"], kept["corners"], kept["edge_peek"]) == ("opus", "high", "round", "off")
    assert (s.settings["values"]["last_model"], s.settings["values"]["last_effort"]) == ("opus", "high")  # pushed
    again = loaded(FakeSettingsStore(), **kept)                              # the app started again on that file
    assert (again.settings["values"]["last_model"], again.settings["values"]["last_effort"]) == ("opus", "high")
    assert again.said() == [] and again.settings["models"] == MODELS         # nothing said; the lists too


def test_the_same_choice_again_writes_nothing():
    """A start with the choice already kept leaves the file and the pages alone."""
    # Catches: the settings file rewritten and every page pushed at every start for nothing.
    s = loaded()                                                             # a first start
    s.service.keep_last_choice("haiku", "low")                               # the first choice
    count, saved = len(s.pushed), dict(s.store.settings)                     # after it
    s.service.keep_last_choice("haiku", "low")                               # the same again
    assert (len(s.pushed), s.store.settings) == (count, saved)               # nothing moved
    s.service.keep_last_choice("haiku", "max")                               # another effort
    assert (len(s.pushed), s.store.settings["last_effort"]) == (count + 1, "max")  # kept and pushed once


@pytest.mark.parametrize("store", [DamagedStore(settings=True), "refused value"])
def test_not_written_while_the_settings_file_has_a_load_problem(store):
    """The start used the defaults (a damaged file, or one holding a refused value): the last choice is not written,
    so the person's file is not replaced by the defaults; the problem stays said."""
    # Catches: a start that silently overwrites a damaged settings file with the defaults.
    s = loaded(store) if store != "refused value" else loaded(size=99, corners="round")  # the start's problem
    before = dict(s.store.settings)                                          # the person's file as it is
    s.service.keep_last_choice("sonnet", "medium")                           # a start worked meanwhile
    assert s.store.settings == before                                        # not written
    assert (s.settings["values"]["last_model"], s.settings["values"]["last_effort"]) == (None, None)  # nothing kept
    assert [p["message"][:12] for p in s.settings["problems"]] == ["settings.jso"]  # still said


def test_not_written_while_the_palette_cannot_be_read():
    """A kept palette that cannot be read (the default one applies, and the setting follows it): a whole write would
    put the default palette's name over the person's; the last choice waits."""
    # Catches: a start that silently replaces the person's palette in the file.
    s = loaded(palette="made-up gone", corners="round")                      # no such palette file
    s.service.keep_last_choice("opus", "low")                                # a start worked meanwhile
    assert s.store.settings == {"palette": "made-up gone", "corners": "round"}  # the file as the person left it
    assert s.settings["values"]["last_model"] is None                        # not kept


def test_a_value_outside_its_list_is_refused_and_nothing_moves():
    """A model or an effort not in its list raises `SettingError` naming the field; nothing is kept or pushed."""
    # Catches: a made-up value kept (the next start would refuse the whole file, the next launch carry it).
    s = loaded()                                                             # a first start
    count, saved = len(s.pushed), dict(s.store.settings)                     # as it was
    for model, effort, name in (("claude-opus", "low", "last_model"), ("opus", "ultra", "last_effort")):
        with pytest.raises(SettingError) as caught:                          # refused
            s.service.keep_last_choice(model, effort)                        # the change
        assert caught.value.name == name                                     # named
    assert (len(s.pushed), s.store.settings) == (count, saved)               # nothing moved


def test_a_save_that_fails_is_logged_and_changes_nothing():
    """The store cannot write: the start that worked is not turned into a failure; the log says why."""
    # Catches: a session started and then answered as an error because its choice could not be written.
    s = loaded(FailingSave())                                                # a full disk
    s.service.keep_last_choice("opus", "high")                               # does not raise
    assert s.settings["values"]["last_model"] is None                        # not kept
    assert [e for e in s.log.events if e[0] == "settings.last_choice"] == [("settings.last_choice", {
        "error": "/made-up/config/ade/settings.json: cannot be written: No space left on device"})]


def test_no_command_but_a_start_writes_it():
    """The person's `setting` command refuses the two names: they are not settings a person sets in the panel."""
    # Catches: the last choice written by a command of the settings panel, or by an outside caller through it.
    s = loaded()                                                             # a first start
    for name in ("last_model", "last_effort"):                               # the two fields
        with pytest.raises(SettingError, match="not a setting only a person changes"):
            s.service.set_person_only(name, "opus")                          # refused
    assert s.store.settings == {}                                            # nothing written
