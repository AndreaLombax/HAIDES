// The act a resume refused for its folder offers («trust this folder and open it», `model/trust`), carried apart from
// the refusal's words: in an answer's `trust` (the new-session panel's resume) or on a card's control (a bring's or a
// wake's). One press sends `trust` with it; no key runs it (↵ never does). The backend runs the resume's line in the
// pane, where Claude Code asks whether to trust the folder and the person answers: the page types nothing into it.
// The keys go to the terminal only once the pane runs that launch and its first output is on screen (a new pty's
// screen starts clear, `js/terminal`): a key meant for the page never answers the dialog.
import { sendCommand } from "./api.js";                              // the one way out
import { getState, subscribe } from "./store.js";                    // the pane as pushed
import { onScreenChange, screenText } from "./terminal.js";          // output written; what the screen shows

let waiting = null;                                                  // what runs at the launch's first output
let hooked = false;                                                  // the two listeners, set once

/**
 * Send `trust` for `offer`; `done` runs once the launch's first output is on screen.
 * @param {{session_id: string, folder: string}} offer the answer's `trust`, or a card control's
 * @param {function(): void} [done] what gives the keys to the terminal (left out: `ade:focus`)
 * @returns {Promise<object>} the answer: once the resume ended, or at once when refused
 */
export function press(offer, done = toTerminal) {
  if (!hooked) { hooked = true; onScreenChange(check); subscribe(check); }  // a write, or a push
  waiting = done;                                                    // until the launch shows its first output
  return sendCommand("trust", { session_id: offer.session_id, folder: offer.folder }).then((answer) => {
    if (!answer.ok && waiting === done) waiting = null;              // refused before any launch: nothing waits
    return answer;                                                   // to the caller, which says a refusal
  });
}

/**
 * At a write and at a push: the pane runs the launch and its screen shows something → the keys go there, once.
 */
function check() {
  const state = getState();                                          // as last pushed
  if (!waiting || !state || state.terminal.kind !== "launch") return;  // nothing waits, or not the launch yet
  if (!screenText().trim()) return;                                  // its first output is not on screen yet
  const run = waiting;                                               // once
  waiting = null;                                                    // spent
  run();                                                             // the keys go to the terminal
}

/**
 * The keys to the terminal, as `js/main` routes them.
 */
function toTerminal() {
  document.dispatchEvent(new CustomEvent("ade:focus", { detail: "terminal" }));  // `js/main` routes it
}
