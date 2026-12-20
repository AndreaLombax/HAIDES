"""The setting `key_menu` through the generic command `setting`: no command and no setter of its own. From
the page each value is checked, kept whole in the settings file and pushed; a word that is neither `shown` nor `hidden`
is refused by the model, naming the setting; an outside caller's `setting key_menu …` is refused by the table at the
control endpoint, as every person-only name is, before any handler runs. Expected values are written out here.
"""
import asyncio                                                               # the table's call is a coroutine

from ade.usecases.commands.table import PAGE_CALLER, Caller, Via             # a person's page, an outside caller
from tests.usecases.rig import Rig, entry                                    # the real wiring over the fakes

CALLER = Caller(Via.CONTROL, "00000000-0000-4000-8000-0000000000fe", "made-up caller")  # another session


def test_the_page_hides_and_shows_the_menu_kept_and_pushed(tmp_path):
    """`hidden`, then `shown`, from the page: each answered as kept, saved whole in the file, pushed."""
    # Catches: the name missing from the command's choices (refused by the table), a value pushed but not kept (back
    # to `shown` at the next start), or kept but not pushed (no page told).
    async def body():
        rig = Rig(tmp_path, [entry("0000000a")])                             # one session
        rig.settings.load()                                                  # as at start
        hide = await rig.table.call("setting", {"name": "key_menu", "value": "hidden"}, PAGE_CALLER)  # from the page
        hidden = (rig.hub.state()["settings"]["values"]["key_menu"], dict(rig.store.settings))  # pushed; kept
        show = await rig.table.call("setting", {"name": "key_menu", "value": "shown"}, PAGE_CALLER)  # back
        shown = (rig.hub.state()["settings"]["values"]["key_menu"], rig.store.settings["key_menu"])  # pushed; kept
        return hide, hidden, show, shown
    hide, hidden, show, shown = asyncio.run(body())                          # one run
    assert hide == {"ok": True, "result": {"name": "key_menu", "value": "hidden"}}  # as kept
    assert hidden[0] == "hidden" and hidden[1]["key_menu"] == "hidden" and hidden[1]["edge_peek"] == "on"  # whole
    assert show == {"ok": True, "result": {"name": "key_menu", "value": "shown"}} and shown == ("shown", "shown")


def test_a_bad_value_is_refused_by_its_name_and_nothing_moves(tmp_path):
    """`off` (the edge peek's word, not this setting's) is refused by the model with the setting named."""
    # Catches: a near miss kept (the next start would then refuse the whole settings file).
    async def body():
        rig = Rig(tmp_path, [entry("0000000a")])                             # one session
        rig.settings.load()                                                  # as at start
        bad = await rig.table.call("setting", {"name": "key_menu", "value": "off"}, PAGE_CALLER)  # neither word
        return bad, rig.hub.state()["settings"]["values"]["key_menu"], dict(rig.store.settings)
    bad, pushed, kept = asyncio.run(body())                                  # one run
    assert bad == {"ok": False, "error": "key_menu: must be one of ['shown', 'hidden'], not 'off'"}  # named
    assert pushed == "shown" and "key_menu" not in kept                      # nothing moved, nothing written


def test_an_outside_caller_is_refused_at_the_control_endpoint(tmp_path):
    """Another session's `setting key_menu hidden`: refused before any handler, the menu left as the person has it."""
    # Catches: a caller able to hide the person's key menu (the view's wing `menu` is any caller's: the setting is not).
    async def body():
        rig = Rig(tmp_path, [entry("0000000a")])                             # one session
        rig.settings.load()                                                  # as at start
        answer = await rig.table.call("setting", {"name": "key_menu", "value": "hidden"}, CALLER)  # from outside
        return answer, rig.hub.state()["settings"]["values"]["key_menu"], rig.hub.state()["driving"]["outside"]
    answer, pushed, notice = asyncio.run(body())                             # one run
    assert answer == {"ok": False, "error": "setting: a person's command, refused at the control endpoint"}
    assert pushed == "shown" and notice is None                              # nothing changed, nothing reached a handler
