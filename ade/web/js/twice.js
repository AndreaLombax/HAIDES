// A key pressed twice («Restart asks, stop does not»): the pending first press — which
// value of the key map, which row, since when — and nothing else. It is the page's own state, like which panel is
// open: the commands do not change, and another page on the same backend shows nothing. Five seconds cancel it; every
// change is told with `ade:twice` (its detail the pending press, or null), so that the list and the menu draw again.
// `js/keys` decides when a press arms, sends or cancels; «hide» uses this module too.

export const WAIT_MS = 5000;                                         // how long a first press waits for its second
let pending = null;                                                  // {value, row, at}, or null
let timer = null;                                                    // the five seconds' timer

/**
 * Hold a first press of `value` on the row `row`, from now; one that was pending is replaced.
 * @param {string} value a value of the key map (`restart`)
 * @param {string} row the row's key
 */
export function arm(value, row) {
  clearTimeout(timer);                                               // a pending press is replaced
  pending = { value, row, at: Date.now() };                          // which, on which row, since when
  timer = setTimeout(cancel, WAIT_MS);                               // five seconds cancel it
  tell();                                                            // drawn
}

/**
 * The pending press, or null.
 * @returns {{value: string, row: string, at: number}|null} which value, which row, since when
 */
export function pressed() {
  return pending;                                                    // as held
}

/**
 * Forget the pending press, if any (the second press, another key, Esc, the time, a selection or a focus that moved).
 */
export function cancel() {
  if (!pending) return;                                              // nothing held
  clearTimeout(timer);                                               // its timer too
  pending = null;                                                    // forgotten
  tell();                                                            // drawn
}

/**
 * Tell the page's modules the pending press changed.
 */
function tell() {
  document.dispatchEvent(new CustomEvent("ade:twice", { detail: pending }));  // the list and the menu draw again
}
