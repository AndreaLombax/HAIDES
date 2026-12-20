// A socket of the page that closes is opened again by itself. The wait before each try is 0.25, 0.5, 1, 2 and 4 s,
// then 5 s for ever, and back to the first after a good open: one that stays open 5 s (a socket closed right after
// its open, as a frozen tab's 1013, is not one). What the page says is counted from the close that began the failed
// tries: nothing for 2 s, then a quiet line (`reconnecting`), and from 30 s that the backend stopped (`stopped`); all
// of it cleared at the next open. A caller's own close opens nothing again and leaves no timer.
// Pure: the sockets are `js/api`'s (the one module that names `WebSocket`); the timers are the page's, or a test's.

export const WAITS_S = [0.25, 0.5, 1, 2, 4];                         // before each of the first five tries
export const LAST_WAIT_S = 5;                                        // before every later one
export const GOOD_OPEN_S = 5;                                        // an open that lasts this long resets the waits
export const QUIET_S = 2;                                            // the quiet line, this long after the close
export const STOPPED_S = 30;                                         // the banner, this long after it
const PAGE = { set: (fn, ms) => setTimeout(fn, ms), clear: (id) => clearTimeout(id) };  // the page's own timers

/**
 * The wait before try `n` (0: the first try after a close, or after a good open's close).
 * @param {number} n the tries made since
 * @returns {number} seconds
 */
export function waitBefore(n) {
  return n < WAITS_S.length ? WAITS_S[n] : LAST_WAIT_S;              // the steps, then the last for ever
}

/**
 * Keep one socket open: `connect()` makes a new one; its caller tells `opened()` and `closed()` at its events.
 * @param {function(): void} connect makes a new socket (the first one is the caller's own)
 * @param {function(string): void} [onState] hears each change of what the page says: "", "reconnecting", "stopped"
 * @param {{set: function(function(): void, number): *, clear: function(*): void}} [timers] the page's, or a test's
 * @returns {{opened: function(): void, closed: function(): void, close: function(): void, tries: function(): number,
 *   state: function(): string}} `close` is the caller's own close: nothing opens again
 */
export function keepOpen(connect, onState = () => {}, timers = PAGE) {
  const k = { tries: 0, state: "", ended: false, down: false };      // the tries since a good open; what is said
  const timer = { retry: null, good: null, quiet: null, stopped: null };  // the four pending timers, by job
  const say = (state) => { if (state !== k.state) { k.state = state; onState(state); } };  // only a change
  const clear = (...jobs) => jobs.forEach((job) => {                 // the named timers, gone
    if (timer[job] !== null) timers.clear(timer[job]);               // pending: cleared
    timer[job] = null;                                               // none
  });
  return {
    opened() {
      clear("good", "quiet", "stopped");                             // a fresh open: nothing pending of the last
      k.down = false;                                                // no close since
      say("");                                                       // nothing said any more
      timer.good = timers.set(() => { timer.good = null; k.tries = 0; }, GOOD_OPEN_S * 1000);  // a good open
    },
    closed() {
      clear("good");                                                 // not a good open
      if (k.ended) return;                                           // the caller's own close: nothing more
      if (!k.down) {                                                 // the first close since an open
        k.down = true;                                               // counted from now
        timer.quiet = timers.set(() => say("reconnecting"), QUIET_S * 1000);  // the quiet line
        timer.stopped = timers.set(() => say("stopped"), STOPPED_S * 1000);   // the banner
      }
      timer.retry = timers.set(() => { timer.retry = null; connect(); }, waitBefore(k.tries) * 1000);  // the next try
      k.tries += 1;                                                  // counted
    },
    close() {
      k.ended = true;                                                // no try from now on
      clear("retry", "good", "quiet", "stopped");                    // no timer left behind
    },
    tries: () => k.tries,                                            // for a check
    state: () => k.state,                                            // for a check
  };
}
