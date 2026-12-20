"""The list read fast while notifications are on,
through `Sessions` over the real wiring of `launcher.build` with the fake list and the fake clock: hidden
under the default `notify` (`all`), a session that turns «your turn» gives its event within one visible interval
(2 s), not one hidden interval (10 s). Every expected value is written out here.
"""
import asyncio                                                               # the use cases are async

from tests.usecases.rig import Rig, entry                                    # the real wiring over the fakes

A = "0000000a"                                                               # one background row
WORKING = {"state": "working", "status": "busy"}                             # «working»
YOUR_TURN = {"state": "done", "status": "idle"}                              # «your turn»


def test_hidden_with_notifications_on_an_event_comes_within_one_visible_interval(tmp_path):
    # Catches: a hidden window read every 10 s while notifications are on, so that a «finished» bubble comes up to
    # ten seconds after the session finished.
    async def body():
        rig = Rig(tmp_path, [entry(A, **WORKING)])                           # working
        await rig.sessions.poll_once()                                       # the first read: no event
        rig.sessions.start()                                                 # on the clock
        rig.sessions.set_visible(False)                                      # no window visible, `notify` all
        rig.cli.entries = [entry(A, **YOUR_TURN)]                            # it finishes
        await rig.clock.advance(1.9)                                         # under one visible interval
        before = list(rig.hub.state()["events"])                             # not read yet
        await rig.clock.advance(0.1)                                         # one visible interval
        rig.sessions.stop()                                                  # no more timers
        return rig.hub.state()["settings"]["values"]["notify"], before, rig.hub.state()["events"]
    notify, before, events = asyncio.run(body())
    assert notify == "all" and before == []                                  # the default; nothing yet
    assert [(e["kind"], e["key"]) for e in events] == [("finished", A)]      # read, and given, within 2 s
