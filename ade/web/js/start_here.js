// «New session in <folder>» of a session row's menu (`js/sessions_menu`; the person: «Revise "New Session Here" to have
// a better and explicative name»): one press starts a Claude Code session in that row's folder (`row.cwd`), with no
// prompt, as the new-session panel's start with nothing typed and its rows untouched: the arguments are the one rule's
// (`panel_choice.startArgs`), given the person's last choice as pushed (`settings.values.last_model`, `last_effort`;
// none kept: `auto`), never a press of the panel's rows, which belongs to the panel. An open panel is closed first, as
// a row's selection closes it (`panels.closeOpen`). Between the press and the new row the message line says «starting a
// session in <folder>…» (`keymenu.say`); the backend selects the new row and attaches its pane (a person's start), and
// the words are taken away once a push shows that row selected; a refused start says why there instead. One start at a
// time: a press while one is pending sends nothing. No key of its own (`n` then ↵ does it from the keys), no icon.
import { sendCommand } from "./api.js";                              // the one way out
import { refused, say } from "./keymenu.js";                         // the message line
import { startArgs } from "./panel_choice.js";                       // a start's arguments, the one rule
import * as panels from "./panels.js";                               // an open panel closed first
import { getState, subscribe } from "./store.js";                    // the last choice; the selection pushed

const CUT = 24;                                                      // a folder's name at most, in characters
let pending = false;                                                 // a start sent, its answer awaited
let awaited = null;                                                  // the new row's key, until a push selects it
subscribe(follow);                                                   // the words go once the new row is selected

/**
 * The entry's words: «New session in <folder>», a name over 24 characters cut to its first 24 and `…` (by code points,
 * never inside one), so that the entry never wraps.
 * @param {string} folder the folder's name as the row's second line writes it (`row.folder`)
 * @returns {string} the entry's words
 */
export function label(folder) {
  const chars = [...folder];                                         // code points, never half of one
  return `New session in ${chars.length > CUT ? `${chars.slice(0, CUT).join("")}…` : folder}`;  // whole, or cut
}

/**
 * The entry's press: a start in the row's folder, unless one is pending.
 * @param {object} row the row as last pushed (`model/state.RowState`: its `cwd` and `folder`)
 */
export function start(row) {
  if (pending) return;                                               // one start at a time: nothing sent
  pending = true; awaited = null;                                    // until its answer
  panels.closeOpen();                                                // as a row's selection closes it
  const values = getState().settings.values;                         // the person's last choice, as pushed
  const args = startArgs(row.cwd, "", { model: values.last_model ?? null, effort: values.last_effort ?? null });
  say(`starting a session in ${row.folder}…`);                       // said until the new row is selected
  sendCommand("start", args).then((answer) => {                      // selected and attached by the backend
    pending = false;                                                 // another press may start again
    if (!answer.ok) return say(refused("start", answer.error));      // why not, in its words
    awaited = answer.result && answer.result.key;                    // the new row, or none (several at once)
    follow(getState());                                              // selected already: the words go now
  });
}

/**
 * Every push: the new row selected takes the words away (a start that selected none leaves them to their time).
 * @param {object} state `model/state.State`
 */
function follow(state) {
  if (!awaited || !state || state.view.selected !== awaited) return;  // not yet, or nothing awaited
  awaited = null;                                                    // done
  say("");                                                           // the line silent again
}
