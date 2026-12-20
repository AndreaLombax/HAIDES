// The folders of the filter's line (the person: show one folder's sessions alone, with nothing to create or assign).
// While the line is open with nothing typed and no folder chosen, and the rows the person sees run in two folders or
// more, the backend offers them (`state.search.folders`, six at most, `folders_more` the others): the list then begins
// with one line a folder (the Lucide `folder`, its label, a dim ` · 4 sessions`), a dim pressable line when there are
// more (`chevron-right` `n more folders`: a press draws every folder, the rest coming in `folders_rest`, then the same
// line as `chevron-down` `fewer folders`, which folds back to six), and one small step before the rows; no title (the
// panel's head names the sessions, a folder line names itself by its icon and its count). `js/sessions` places these
// elements before the rows, and they scroll with them. A press on a folder's line,
// or ↵ on it, sends `filter-folder` with its path: the line then draws the folder (`state.search.folder`) between its
// `/` and its field, and the backend draws that folder's rows alone. A press on the folder in the line, or ⌫ in the
// empty field, lets it go (`filter-folder` with none), the line staying open; Esc, the `✕` and the lens close the line
// and the folder with it (the backend's `filter` closing). The keys, from the field and from the list alike (`js/filter`
// asks `key`): ↓ with no line highlighted goes to the first folder line from the field, or from the list when no drawn
// row is selected; ↑ ↓ move inside the offer; ↓ past its last line selects the first row and brings it into view,
// even when it was the selection already; ↑ from the first row comes
// back to the last folder line; ↵ chooses the highlighted one. The line of the rest is one more line for the keys:
// ↓ from the last folder line reaches it, ↵ folds or unfolds, ↓ past it selects the first row, ↑ from the first row comes
// back to it. Whether the rest is unfolded is this page's own, as the highlight: it lasts while the filter's line is
// open (a folder chosen and let go finds it as it was) and ends when the line closes. With no line highlighted every
// other key is the line's. A press on a row and a character typed end the highlight (`unlight`, asked by `js/filter`).
// Each element of the offer is built once and kept while it is offered (a folder's line by its path): a push changes its
// label, its count or its highlight in place, and a line is made or dropped only when its folder enters or leaves the
// offer; the highlight follows its folder, not its place, and goes with it.
// Nothing here is drawn in the accent; nothing is decided here but which line is highlighted (this page's own).
import { sendCommand } from "./api.js";                              // the one way out
import { refused, say } from "./keymenu.js";                         // an answer the person should read
import * as lines from "./folder_lines.js";                           // the offer's elements, built once and kept
import { icon, span } from "./look.js";                              // the look's small builders, the folder's icon
import * as panels from "./panels.js";                               // the first row selected as an arrow does
import { getState } from "./store.js";                               // the last push

const FOLD = Symbol("fold");                                         // the line of the rest, as a highlight
let lit = null;                                                      // the highlighted folder's path, FOLD; null: none
let unfolded = false;                                                // every folder drawn (the rest unfolded)
let asked = false;                                                   // a folder chosen here, its push not drawn yet
let chipEl = null;                                                   // the folder drawn in the line
let chipName = null;                                                 // its label

/**
 * The folder in the line, built once (`js/filter` places it between its `/` and its field); hidden while none is
 * chosen. A press lets it go, the line staying open; so does ⌫ in the empty field. Never a Tab stop: those are its
 * two ways.
 * @returns {HTMLElement} the control
 */
export function chip() {
  chipEl = document.createElement("button");                         // a control of the look
  chipEl.type = "button";                                            // never a form's
  chipEl.tabIndex = -1;                                              // not a Tab stop: a press, or ⌫ in the field
  chipEl.className = "filter-chip";                                  // styled by `edit.css`
  chipEl.title = "Show every folder";                                // what a press does
  chipEl.hidden = true;                                              // none chosen yet
  chipName = span("name", "");                                       // the label, cut with `…` when long
  chipEl.append(icon("folder"), chipName);                           // the icon, then the label
  chipEl.addEventListener("mousedown", (event) => event.preventDefault());  // the field keeps the focus
  chipEl.addEventListener("click", () => letGo());                   // every folder again
  return chipEl;                                                     // placed by `js/filter`
}

/**
 * Draw the pushed state: the folder in the line, or none; the highlight kept inside the offer.
 * @param {object} state `model/state.State`
 */
export function render(state) {
  asked = false;                                                     // a push drawn: the folder chosen, or not
  const chosen = state.view.filter === null ? null : state.search.folder;  // as the backend draws it
  if (chipEl.hidden !== !chosen) chipEl.hidden = !chosen;            // shown while one is chosen
  if (chosen && chipName.textContent !== chosen.label) chipName.textContent = chosen.label;  // its label
  if (state.view.filter === null) unfolded = false;                  // the line closed: folded
  if (!items(state).includes(lit)) lit = null;                       // its folder, or its line, still drawn
}

/**
 * Whether a folder is chosen (the field then says nothing: its placeholder goes).
 * @param {object} state `model/state.State`
 * @returns {boolean} chosen
 */
export function chosen(state) {
  return state.view.filter !== null && !!state.search.folder;        // as pushed
}

/**
 * Whether a line of the offer is highlighted, a folder's or the rest's, or a folder was chosen here and the push that
 * draws it has not been drawn yet (`js/filter`: its field draws no caret then, nor in between).
 * @returns {boolean} highlighted, or a folder on its way
 */
export function highlighted() {
  return lit !== null || asked;                                      // this page's own
}

/**
 * Whether the offer is drawn: the line open, nothing typed, no folder chosen, two folders or more (the backend's).
 * @param {object} state `model/state.State`
 * @returns {boolean} drawn
 */
function offered(state) {
  return state.view.filter !== null && !state.search.folder && state.search.folders.length > 0;  // as pushed
}

/**
 * The offer as drawn for `state`, for the list's redraw test (`js/sessions` watches it with the rows): whether it is
 * drawn (the line AND `search`, never `search` alone: a close's first frame still holds the folders) and what it holds.
 * @param {object} state `model/state.State`
 * @returns {object|null} the folders and the number beyond; null: not drawn
 */
export function offer(state) {
  return offered(state) ? { folders: shown(state), more: state.search.folders_more, unfolded } : null;  // as drawn
}

/**
 * The folders whose lines are drawn: the six, then the rest while unfolded.
 * @param {object} state `model/state.State`
 * @returns {object[]} `model.history_state.FolderOffer` each, in the offer's order
 */
function shown(state) {
  return unfolded ? [...state.search.folders, ...state.search.folders_rest] : state.search.folders;  // folded: six
}

/**
 * What the keys move over, in order: each folder line drawn, then the line of the rest when there is one.
 * @param {object} state `model/state.State`
 * @returns {Array<string|symbol>} the folders' paths, and FOLD
 */
function items(state) {
  if (!offered(state)) return [];                                    // nothing drawn
  return [...shown(state).map((f) => f.path), ...(state.search.folders_more ? [FOLD] : [])];  // the lines, the fold
}

/**
 * The offer's elements, in the list's order before the rows: a line a folder, the line of the rest when there are
 * more, the small step; none when it is not drawn.
 * @param {object} state `model/state.State`
 * @returns {HTMLElement[]} the elements, or nothing
 */
export function elements(state) {
  if (!offered(state)) return [];                                    // nothing drawn
  const folders = shown(state), more = state.search.folders_more;    // the lines drawn, the number beyond
  lines.prune(folders.map((f) => f.path));                          // the lines of folders gone
  const rest = more ? [lines.fold(more, unfolded, lit === FOLD, turn)] : [];  // never the list's own words
  return [...folders.map((f) => lines.line(f, f.path === lit, choose)), ...rest,  // a line a folder, the rest's line,
    lines.gap()];                                                    // then the small step before the rows
}

/**
 * How many elements the offer puts before the rows (`js/sessions` shifts the selected row's index by it).
 * @param {object} state `model/state.State`
 * @returns {number} the elements
 */
export function count(state) {
  return offered(state) ? shown(state).length + (state.search.folders_more ? 2 : 1) : 0;  // lines, the step
}

/**
 * Fold or unfold the rest; the list draws it again (`js/sessions` listens to `ade:folders`).
 */
function turn() {
  unfolded = !unfolded;                                              // this page's own
  document.dispatchEvent(new CustomEvent("ade:folders"));            // drawn now, no push needed
}

/**
 * A key of the line's (`js/filter`, from the field or the list): ↑ ↓ ↵ over the offer, ⌫ in the empty field.
 * @param {string} name `up`, `down`, `enter` or `back`
 * @param {boolean} fromField the field has the keys (else the list)
 * @param {string} typed the field's text now
 * @returns {boolean} true: held here; false: the line's own
 */
export function key(name, fromField, typed) {
  const state = getState();                                          // the last push
  if (!state) return false;                                          // nothing drawn yet
  if (name === "back") return backKey(state, fromField, typed);      // ⌫: the folder let go
  if (!offered(state)) return false;                                 // as without the offer
  const keys = state.search.keys, paths = items(state);              // what is drawn
  if (name === "enter" && lit === FOLD) return (turn(), true);        // the rest folded or unfolded
  if (name === "enter") return lit !== null ? (choose(lit), true) : false;  // the highlighted one chosen
  if (lit !== null) return moveInside(name === "up" ? -1 : 1, keys, paths);  // inside the offer
  const row = keys.indexOf(state.view.selected);                     // the selected row among those drawn
  if (name === "down" && (fromField || row < 0)) return highlight(paths[0]);  // the first folder line
  if (name === "up" && keys.length && row === 0) return highlight(paths[paths.length - 1]);  // the last one
  return false;                                                      // a row's key, as today
}

/**
 * ⌫ in the EMPTY field with a folder chosen lets it go; elsewhere the field's own.
 * @param {object} state `model/state.State`
 * @param {boolean} fromField the field has the keys
 * @param {string} typed the field's text now
 * @returns {boolean} held
 */
function backKey(state, fromField, typed) {
  if (!fromField || typed !== "" || !chosen(state)) return false;    // the field's own
  letGo();                                                           // every folder again
  return true;                                                       // held
}

/**
 * Move the highlight inside the offer; past its last line the first row is selected, as ↓ does today, and brought into
 * view: when it is the selection already (↑ from it only moved the highlight), no push moves the list, so the list is
 * asked (`ade:folders` with `reveal`, `js/sessions`).
 * @param {number} delta -1 up, +1 down
 * @param {string[]} keys the rows drawn
 * @param {Array<string|symbol>} paths the folder lines, then FOLD, in order
 * @returns {boolean} held
 */
function moveInside(delta, keys, paths) {
  const next = paths.indexOf(lit) + delta;                           // the next line
  if (next >= paths.length && keys.length) {                         // past the last: the rows
    highlight(null);                                                 // none highlighted
    panels.select({ session: keys[0] });                             // the first row, as an arrow selects it
    if (getState().view.selected === keys[0]) {                      // already the selection: no new one to show
      document.dispatchEvent(new CustomEvent("ade:folders", { detail: "reveal" }));  // the list brings it into view
    }
    return true;                                                     // held
  }
  return highlight(paths[Math.max(0, Math.min(paths.length - 1, next))]);  // stays inside
}

/**
 * Highlight one folder's line, the line of the rest, or none, drawn in place (a push draws it with the lines).
 * @param {string|symbol|null} path the folder, FOLD, or null
 * @returns {boolean} held
 */
function highlight(path) {
  lit = path;                                                        // this page's own
  lines.mark(lit === FOLD ? null : lit, lit === FOLD);               // drawn in place
  return true;                                                       // held
}

/**
 * End the highlight, drawn in place: the person acted elsewhere (a row pressed, a character typed), so ↵ from the list
 * no longer chooses a folder; whether the rest is unfolded stays.
 */
export function unlight() {
  highlight(null);                                                   // none highlighted
}

/**
 * Forget the highlight (the line closed).
 */
export function reset() {
  lit = null;                                                        // none
  unfolded = false;                                                  // folded
}

/**
 * Show one folder alone.
 * @param {string} path the folder's first row's `cwd`
 */
function choose(path) {
  lit = null;                                                        // the offer goes
  asked = true;                                                      // no caret until the push is drawn
  document.dispatchEvent(new CustomEvent("ade:caret"));              // `js/filter` works it out now (a press too)
  send({ folder: path });                                            // the push draws it
}

/**
 * Every folder again, the line staying open.
 */
function letGo() {
  send({});                                                          // the push draws the offer again
}

/**
 * Send `filter-folder` with `args`; a refusal is said, and a folder asked for is no longer on its way (the caret back).
 * @param {object} args `{folder}` or none
 */
function send(args) {
  sendCommand("filter-folder", args).then((answer) => {              // the push answers
    if (answer.ok) return;                                           // the push draws it
    say(refused("filter-folder", answer.error));                     // said
    asked = false;                                                   // nothing on its way: no state keeps it away
    document.dispatchEvent(new CustomEvent("ade:caret"));            // `js/filter` works it out again
  });
}
