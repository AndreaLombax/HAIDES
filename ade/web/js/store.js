// The pushed state, held once for every module of the page. The backend's tree is kept as it arrives:
// nothing here changes, derives or decides anything.

let current = null;                                                  // the last pushed state; null before the first
const listeners = new Set();                                         // the modules that draw it

/**
 * The last pushed state.
 * @returns {object|null} `model/state.State`, or null before the first push
 */
export function getState() {
  return current;                                                    // as the backend sent it
}

/**
 * Keep a newly pushed state and tell every listener.
 * @param {object} state `model/state.State`
 */
export function setState(state) {
  current = state;                                                   // replaces the previous one whole
  for (const listener of listeners) listener(current);               // each module draws it
}

/**
 * Be told every pushed state; when one is already here, at once.
 * @param {function(object): void} listener called with each state
 * @returns {function(): void} stops the listening
 */
export function subscribe(listener) {
  listeners.add(listener);                                           // told from now on
  if (current !== null) listener(current);                           // and now, when there is something to draw
  return () => listeners.delete(listener);                           // for a module that leaves
}
