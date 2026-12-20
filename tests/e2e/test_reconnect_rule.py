"""The reopen's rule (`js/reconnect.js`), imported in headless Chrome from the fake app's page and driven on a clock
of the check's own (no time passes but the clock's):

R1. A socket that never opens is tried again 0.25, 0.5, 1, 2 and 4 s after each close, then every 5 s.
R2. An open that stays open 5 s takes the waits back to the first; one that closes after 100 ms does not.
R3. What the page says, from the close that began the failed tries: nothing before 2 s, `reconnecting` from 2 s,
    `stopped` from 30 s; nothing again at the next open.
R4. After the caller's own close nothing opens and no timer is left, a try pending or not.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_reconnect_rule.py
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair                                      # the fake app, Chrome

pytestmark = pytest.mark.browser                                             # collected only with --e2e
# the clock: `set` and `clear` as the page's timers, `advance(ms)` runs every timer due, in order, at its instant;
# `kept(fail)` makes a socket that `fail`s (closes at once) at each try, recording each try's instant
RULE = """(async () => {
  const r = await import('./js/reconnect.js');
  const clock = { now: 0, queue: [], id: 0 };
  const timers = {
    set: (fn, ms) => { clock.id += 1; clock.queue.push({ id: clock.id, at: clock.now + ms, fn }); return clock.id; },
    clear: (id) => { clock.queue = clock.queue.filter((t) => t.id !== id); },
  };
  const advance = (ms) => {
    const end = clock.now + ms;
    for (;;) {
      clock.queue.sort((a, b) => a.at - b.at || a.id - b.id);
      const next = clock.queue[0];
      if (!next || next.at > end) break;
      clock.queue.shift(); clock.now = next.at; next.fn();
    }
    clock.now = end;
  };
  const kept = (fail) => {
    const s = { tries: [], said: [], keeper: null };
    s.keeper = r.keepOpen(() => { s.tries.push(clock.now); if (fail()) s.keeper.closed(); }, (x) => s.said.push([clock.now, x]), timers);
    return s;
  };
  const seen = { waits: [0, 1, 2, 3, 4, 5, 6].map(r.waitBefore) };
  let s = kept(() => true);
  s.keeper.closed(); advance(40000);
  seen.r1 = s.tries.slice(0, 8); seen.r3 = s.said;
  s.keeper.close(); seen.r4_pending = clock.queue.length;
  clock.queue = [];
  let failing = true; s = kept(() => failing);
  s.keeper.closed(); advance(3750);
  failing = false; advance(4000);
  s.keeper.opened(); seen.r3_open = s.said.slice(); advance(100); s.keeper.closed();
  const atShort = clock.now; advance(6000);
  seen.r2_short = s.tries.filter((t) => t > atShort).map((t) => t - atShort);
  s.keeper.opened(); advance(5000);
  const atGood = clock.now; s.keeper.closed(); advance(2000);
  seen.r2_good = s.tries.filter((t) => t > atGood).map((t) => t - atGood);
  s.keeper.close(); seen.r4_after = clock.queue.length; const before = s.tries.length; advance(60000);
  seen.r4_tries = s.tries.length - before;
  return seen;
})()"""


def test_the_waits_the_reset_the_three_ages_and_a_closed_object(tmp_path, request):
    """Every value read once, then judged."""
    async def checks(person, _app) -> dict:
        """The rule, on the check's clock, in the page."""
        return await person.page.eval(RULE)                                  # plain values
    seen = run_pair(tmp_path, request, ("look",), checks)                    # any page of the app
    print(f"seen: {json.dumps(seen)}")                                       # every value, before any is judged
    # Catches: a wait list that grows past 5 s, or starts anywhere but 0.25 s.
    assert seen["waits"] == [0.25, 0.5, 1, 2, 4, 5, 5]
    # Catches: tries made at other instants than the waits say (each after the close of the try before).
    assert seen["r1"] == [250, 750, 1750, 3750, 7750, 12750, 17750, 22750], seen["r1"]
    # Catches: a page that speaks at the close, waits past 2 s for the quiet line, or never says it stopped.
    assert seen["r3"] == [[2000, "reconnecting"], [30000, "stopped"]], seen["r3"]
    # Catches: what the page says kept after an open (the open clears it).
    assert seen["r3_open"][-1][1] == "", seen["r3_open"]
    # Catches: an open that closed after 100 ms taken as good (the waits back to 0.25 s instead of the sixth, 5 s).
    assert seen["r2_short"] == [5000], seen["r2_short"]
    # Catches: a good open (5 s) that leaves the long wait in place.
    assert seen["r2_good"] == [250], seen["r2_good"]
    # Catches: a timer left behind, or a try made, after the caller's own close.
    assert seen["r4_pending"] == 0 and seen["r4_after"] == 0 and seen["r4_tries"] == 0, seen
