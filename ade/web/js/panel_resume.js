// The new-session panel's past conversations (the person's request: «The "resume" (claude --resume) functionality …
// it can go into the plus icon»): the chosen folder's past Claude Code conversations, as the backend answers
// `resumable` for it, newest first, fifty at most. Under the panel's start, above «elsewhere»: a rule, a dim head
// «Resume a conversation» | «started in this folder», one box of rows drawn as the history's (`js/history_row`):
// `name · folder · since` (and the dim word `hidden` for one the app hides), under it its first prompt's opening
// words, «↵ resume» at the right; under the box one dim line for what was not searched or could not be read. Not
// drawn, and nothing of it in the page, while there is nothing to show. The first folder is asked for at once,
// another one once it was kept a moment (arrows over the table ask once), never once the panel closed; an answer for
// another folder is dropped. ↑ ↓ move, ↵ or a press on a row resumes it (`resume`) and the panel closes once it
// is listed and selected (a refusal is said in the panel's line, and the panel stays; one refused for its folder
// also draws the act «trust this folder and open it» under the rows, a press only: `js/trust`); Esc closes the
// panel; ↑ from the first row gives the prompt back, ↓ from the last goes on to «elsewhere». Its keydown stops every key but the
// window's chords (the rule of `js/panel_history`). Three rows in sight, the rest under `… n more` (`js/scroll`).
import { sendCommand } from "./api.js";                              // the one way out
import { historyRow } from "./history_row.js";                       // the history's row
import { chordOf } from "./keys.js";                                 // a key's name in the key map
import { refused, say } from "./keymenu.js";                         // an answer the person should read
import { control, span } from "./look.js";                           // the look's small builders
import { makeList } from "./scroll.js";                              // clipped, `… n more`
import { getState } from "./store.js";                               // the window's chords
import * as trust from "./trust.js";                                 // a resume refused for its folder: the act

const SETTLE_MS = 300;                                               // a folder kept this long is asked for (one
                                                                     // opening costs the backend about 160 ms)
const IN_SIGHT = 3;                                                  // rows in sight: the block fits under the start at 1440×900
let rows = [];                                                       // the past conversations, as answered
let at = -1;                                                         // the highlighted row; -1: none
let folder = null;                                                   // the folder the rows are for (asked, or shown)
let parts = null;                                                    // the block's elements, while mounted
let timer = null;                                                    // the ask a new folder waits for
let busy = false;                                                    // a resume was sent and has not answered
let asked = false;                                                   // a folder was asked for since the mount
let offered = null;                                                  // the trust act a refused resume offers, or null
const OFFER = "trust this folder and open it";                       // its words (`model/trust.OFFER`)
let hooks = { back() {}, next() { return false; }, close() {}, said() {} };  // the panel's ways out and its line

/**
 * Build the block for a panel just opened; nothing is asked until a folder is handed on (`show`).
 * @param {{back: function(): void, next: function(): boolean, close: function(): void, said: function(string): void}}
 *   given give the prompt the keys; enter «elsewhere»; close the panel; say a line in the panel's words
 * @returns {HTMLElement} the block, placed by `js/panel_new` under its start
 */
export function mount(given) {
  hooks = given;                                                     // the panel's ways out
  clearTimeout(timer);                                               // nothing pending from an older panel
  rows = []; at = -1; folder = null; busy = false; asked = false;    // fresh
  const block = div("panel-resume");                                 // at the column's width (the panel's grid)
  block.hidden = true;                                               // empty and not drawn until there is something
  const list = div("resume-list history-list");                      // the history's box of rows
  list.style.setProperty("--history-rows", String(IN_SIGHT));        // its rows in sight (edit.css bounds the box)
  list.tabIndex = 0;                                                 // a stop for Tab; it takes the keys when entered
  list.addEventListener("keydown", onKey);                           // its own: never the panel box's
  const rowsOf = makeList(list);                                     // clipped, `… n more`
  const more = list.querySelector(".list-more");                     // the hint, drawn under the box (the history's)
  const note = div("history-empty resume-note");                     // the dim line under it
  const offer = control(OFFER, OFFER, pressOffer);                   // the trust act, under the rows
  offer.classList.add("resume-trust");                               // drawn as a card's control (panel.css)
  offer.addEventListener("mousedown", (event) => event.preventDefault());  // a press never takes the focus
  offer.hidden = true;                                               // until a refused resume offers it
  offered = null;                                                    // none in a fresh panel
  parts = { block, list, note, offer, rows: rowsOf, held: [div("rule"), head(), list, more, note, offer] };  // in order
  return block;                                                      // to the panel
}

/**
 * The folder chosen now (a row's path, or the field's answer; null: none). Another folder than the last empties the
 * block and asks for its conversations a moment later, so that arrows over the table ask once.
 * @param {string|null} chosen the folder, absolute
 */
export function show(chosen) {
  if (!parts || chosen === folder) return;                           // closed, or the same folder
  folder = chosen;                                                   // from now on
  clearTimeout(timer);                                               // the last ask waits no more
  rows = []; at = -1;                                                // nothing of the last folder
  offer(null);                                                       // nor its offer
  draw("");                                                          // emptied: not drawn
  if (!chosen) return;                                               // no folder: nothing to ask
  timer = setTimeout(() => parts && parts.block.isConnected && load(chosen), asked ? SETTLE_MS : 0);  // the first
  asked = true;                                                      // at once, the next once settled; while open
}

/**
 * Give the block the keys (↓ from the prompt, or ↑ from «elsewhere»): its first row highlighted, or its last.
 * @param {boolean} [last] the last row (from below)
 * @returns {boolean} false while no row is drawn (the keys stay where they are)
 */
export function enter(last = false) {
  if (!parts || !rows.length || parts.block.hidden) return false;    // nothing to go to
  at = last ? rows.length - 1 : 0;                                   // from above, or from below
  drawRows();                                                        // highlighted
  parts.list.focus();                                                // the keys here
  return true;                                                       // entered
}

/**
 * Ask for the folder's past conversations and draw them; an answer for another folder, or for a block built before,
 * is dropped.
 * @param {string} asked the folder
 */
function load(asked) {
  const mine = parts;                                                // the block this answer is for
  sendCommand("resumable", { folder: asked }).then((answer) => {     // newest first
    if (!parts || parts !== mine || folder !== asked) return;        // another panel, or another folder now
    if (!answer.ok) return say(refused("resumable", answer.error));  // said, never drawn as none
    rows = answer.result.rows;                                       // as answered
    at = Math.min(at, rows.length - 1);                              // a highlight that still points at a row
    draw(answer.result.note);                                        // drawn
  });
}

/**
 * The block as answered: drawn with a row or a word to say, else not drawn.
 * @param {string} note the dim line's words, or ""
 */
function draw(note) {
  const shown = rows.length > 0 || !!note;                           // something to show
  parts.block.hidden = !shown;                                       // else no block
  if (!shown) parts.block.replaceChildren();                         // and nothing of it in the page
  else if (!parts.block.firstChild) parts.block.replaceChildren(...parts.held);  // its parts, in their order
  parts.list.hidden = rows.length === 0;                             // the box only with rows
  parts.note.hidden = !note;                                         // the line only with words
  parts.note.textContent = note;                                     // the backend's words
  drawRows();                                                        // the rows
}

/**
 * The rows, the highlighted one by the panels' chosen rule.
 */
function drawRows() {
  parts.rows.setRows(rows.map((r, i) => row(r, i)));                 // made again: the answer is short
  if (at >= 0) parts.rows.reveal(at);                                // the highlighted one in sight
}

/**
 * One row, the history's: «↵ resume» at its right; a press on it resumes it.
 * @param {object} r `model/resumable.ResumableState`
 * @param {number} i its place
 * @returns {HTMLElement} the row
 */
function row(r, i) {
  const acts = div("");                                              // the right of the row
  acts.append(span("where resume-go", "↵ resume"));                  // dim, as the row's other words
  const el = historyRow(r, i === at, acts);                          // drawn as the history draws
  el.addEventListener("click", () => resume(r));                     // a press resumes it
  return el;                                                         // placed by the list
}

/**
 * The block's head: its name at the left, a dim note at the right (the panel's head vocabulary).
 * @returns {HTMLElement} the head
 */
function head() {
  const el = div("field-head");                                      // one dim line
  const name = document.createElement("label");                      // its name, which takes the room (panel.css)
  name.textContent = "Resume a conversation";                        // the block's name
  el.append(name, span("", "started in this folder"));               // name | note
  return el;                                                         // the first line of the block
}

/**
 * The block's keys: ↑ ↓ move (↑ from the first row gives the prompt back, ↓ from the last enters «elsewhere»),
 * ↵ resumes, Esc closes the panel; every key but the window's chords stops here.
 * @param {KeyboardEvent} event the key
 */
function onKey(event) {
  const chord = chordOf(event), state = getState();                  // its name; the chords the page keeps
  if (chord && state && state.window_keys.includes(chord)) return;   // the reserved chord, the zoom: as anywhere
  event.stopPropagation();                                           // never the panel box's, never the key map's
  if (event.key === "Escape") { event.preventDefault(); return hooks.close(); }  // the panel closes
  if (event.key === "Enter") { event.preventDefault(); return at >= 0 && resume(rows[at]); }  // resumed
  if (event.key !== "ArrowUp" && event.key !== "ArrowDown") return;  // nothing else is the block's
  event.preventDefault();                                            // a row, not the page
  const down = event.key === "ArrowDown";                            // the way
  if (!down && at <= 0) { at = -1; drawRows(); return hooks.back(); }  // back to the prompt
  if (down && at >= rows.length - 1) { if (hooks.next()) { at = -1; drawRows(); } return; }  // on to «elsewhere»
  at = Math.max(0, Math.min(rows.length - 1, at + (down ? 1 : -1)));  // the next one
  drawRows();                                                        // highlighted
}

/**
 * `resume`: the conversation continued in the folder, made the app's own and selected (a hidden one restored as the
 * history restores it); the panel closes once it is. A refusal is said in the panel's line; the panel stays.
 * @param {object} r the row's conversation
 */
function resume(r) {
  if (busy || !folder) return;                                       // one at a time
  busy = true;                                                       // until it answers
  hooks.said("resuming…");                                           // said while it runs
  sendCommand("resume", { session_id: r.session_id, folder }).then((answer) => {  // the person's pick
    busy = false;                                                    // it may be tried again
    if (answer.ok) return hooks.close();                             // in the list, selected
    hooks.said(answer.error);                                        // in the panel's words
    offer(answer.trust || null);                                     // refused for its folder: the act, apart
  });
}

/**
 * The trust act offered under the rows (an answer's `trust`), or taken away (null).
 * @param {{session_id: string, folder: string}|null} given the answer's offer
 */
function offer(given) {
  offered = given;                                                   // pressed as it was answered
  if (!parts) return;                                                // closed meanwhile
  parts.offer.hidden = !given;                                       // drawn only with one
  if (given) parts.offer.scrollIntoView({ block: "nearest" });       // in sight under the rows: the panel scrolls
}

/**
 * A press on the offer (never a key): `trust` (`js/trust`); the panel closes once the launch's first output shows,
 * which gives the keys to the terminal; a refusal is said in the panel's line.
 */
function pressOffer() {
  if (!offered || busy) return;                                      // nothing offered, or a resume answers
  const given = offered;                                             // this one
  offer(null);                                                       // pressed once
  hooks.said("opening…");                                            // said while the pane opens
  trust.press(given, () => hooks.close()).then((answer) => {         // the panel's close gives the keys
    if (!answer.ok && parts) hooks.said(answer.error);               // refused before the pane opened
  });
}

/**
 * A block.
 * @param {string} cls its classes
 * @returns {HTMLElement} a div
 */
function div(cls) {
  const el = document.createElement("div");                          // a block
  el.className = cls;                                                // styled by `edit.css` and `panel.css`
  return el;                                                         // placed by the caller
}
