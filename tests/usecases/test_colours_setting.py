"""The setting `colours` through its use case and its command: set beside `corners`, checked, kept
whole in the settings file and pushed in the settings' `values` (the page reads it there, as `edge_peek`); the command
`colours value` is any caller's, as `corners` is. Expected values are written out.
"""
import asyncio                                                               # the table's call is a coroutine

import pytest                                                                # refusals

from ade.model.settings import SettingError                                  # the model's refusal
from ade.usecases.commands.table import PAGE_CALLER, Caller, Via             # a person's page, an outside caller
from tests.usecases.rig import Rig, Sink, entry                              # the real wiring over the fakes
from tests.usecases.settings_rig import Settled                              # the service over the fakes

CALLER = Caller(Via.CONTROL, "00000000-0000-4000-8000-0000000000ff", "made-up caller")  # another session


def loaded(**stored) -> Settled:
    """The service over a store holding `stored` as `settings.json`, loaded as at start."""
    s = Settled()                                                            # fresh fakes
    s.store.settings = dict(stored)                                          # what was kept
    s.service.load()                                                         # at start
    return s                                                                 # ready


def test_each_value_is_kept_whole_read_back_and_pushed():
    """`coloured`, then `quiet`: each saved in the settings file (whole, the other values beside it) and pushed."""
    # Catches: a setting pushed but not kept (quiet again at the next start), or kept but not pushed (no page told).
    s = loaded(corners="round")                                              # another value kept before
    s.service.set_colours("coloured")                                        # the coloured labels
    assert (s.store.settings["colours"], s.store.settings["corners"]) == ("coloured", "round")  # kept whole
    assert s.settings["values"]["colours"] == "coloured"                     # pushed
    again = loaded(**s.store.settings)                                       # the next start reads it back
    assert again.settings["values"]["colours"] == "coloured" and again.said() == []  # as kept, nothing said
    s.service.set_colours("quiet")                                           # back
    assert (s.store.settings["colours"], s.settings["values"]["colours"]) == ("quiet", "quiet")


def test_a_bad_value_is_refused_and_nothing_moves():
    """A word that is neither `quiet` nor `coloured` raises `SettingError` naming the setting; nothing moves."""
    # Catches: a near miss accepted and kept (the next start would then refuse the whole file).
    s = loaded()                                                             # quiet by default
    before, saved, count = s.hub.state()["settings"], dict(s.store.settings), len(s.pushed)  # as it was
    for bad in ("Coloured", "colored", ""):                                  # near misses
        with pytest.raises(SettingError) as caught:                          # refused
            s.service.set_colours(bad)                                       # the change
        assert caught.value.name == "colours"                                # named
    assert (s.hub.state()["settings"], s.store.settings, len(s.pushed)) == (before, saved, count)  # nothing moved


def test_the_command_for_a_page_and_for_an_outside_caller(tmp_path):
    """`colours value` answers as `corners` does, from the page and from outside (it changes no view); a value of
    neither word is refused by the table's own check."""
    # Catches: a setting made a person's only, a command that changes the view (refused to a caller while the person
    # types), or a third value let through to the use case.
    async def body():
        rig = Rig(tmp_path, [entry("0000000a")])                             # one session
        rig.settings.load()                                                  # as at start
        await rig.sessions.poll_once()                                       # listed
        page = rig.terminal.join(Sink())                                     # one page
        rig.terminal.report(page, "input", False)                            # the person pressed a key just now
        coloured = await rig.table.call("colours", {"value": "coloured"}, PAGE_CALLER)  # from the page
        after_page = rig.hub.state()["settings"]["values"]["colours"]        # pushed
        quiet = await rig.table.call("colours", {"value": "quiet"}, CALLER)  # from outside, in the quiet period
        after_caller = rig.hub.state()["settings"]["values"]["colours"]      # pushed
        bad = await rig.table.call("colours", {"value": "loud"}, PAGE_CALLER)  # neither word
        after_bad = rig.hub.state()["settings"]["values"]["colours"]         # unchanged
        return coloured, after_page, quiet, after_caller, bad, after_bad, rig.store.settings["colours"]
    coloured, after_page, quiet, after_caller, bad, after_bad, kept = asyncio.run(body())  # one run
    assert (coloured, after_page) == ({"ok": True, "result": None}, "coloured")  # applied from the page
    assert (quiet, after_caller) == ({"ok": True, "result": None}, "quiet")  # and from outside
    assert bad == {"ok": False, "error": "colours: argument 'value' must be one of the choices ['quiet', 'coloured'], "
                                         "not 'loud'"}                       # the table's own check
    assert (after_bad, kept) == ("quiet", "quiet")                           # the refusal changed nothing
