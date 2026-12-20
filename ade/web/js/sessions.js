// The session list in `#sessions`: its head (`js/sessions_head`: the count, `+`, «n need you»); numbered rows with
// the status dot, the folder, the state words and `+n,-n`, all as pushed in `state.rows`. A click or ↵ sends `select`.
// A click does what ↵ does (`select … now`, the backend opening the row from a fresh read and
// waking one that is not running); the keys follow it to the terminal when it gets a pty (`js/keys`, `openRow`).
// The page draws what changed: the head is built once and its words patched; a row's element lives
// as long as its key is listed, and a push changes only the parts of it that changed; one listener on the list takes
// a press by the row key under the pointer at its down and at its up, whatever a push did to the elements between.
// The label folds the list (`collapse sessions`, as Files' label does): the backend keeps the fold in
// `view.collapsed`; while it holds `sessions` the rows and `… n more` are hidden and the head stays whole. The keys do
// what they do unfolded, as with Files folded: ↑ ↓ still move the selection (the top line names it), ↵ opens it.
// How long who waits has waited is the backend's words (`row.waited`, `state.waited`),
// each drawn in an element of its own after the words and after «n need you», which keep exactly their text.
// A first press of restart (`js/twice`) is drawn in place of its row's words and wait, the folder (or
// a layer's own start of the line) before them kept: `r again to restart · esc`, the chord as the menu draws it; the list draws
// again when the pending press changes (`ade:twice`); `d again to hide · esc` the same way.
// The edit mode (`js/edit`): its pencil and tag stand beside `+`; in the mode a press on a row selects it (its name
// too) and opens nothing. A double press on a name renames it, the mode on or off; the name of the row being renamed
// is left alone by a push, and a press or a double press in its field is no row's.
// Claude Code's agent view keeps a row of its own first in the list (`js/view_row`, `data-key` `agents`), before every
// session row, while the backend keeps its place; a press on it is its own (never a session's, never renamed), and
// while it is lit the list shows its top.
// A right press on a row or on the list's ground opens its menu (`js/sessions_menu`, which listens itself); a row drawn
// again while its menu is open gets its band back (`menu.row`, after its class is written).
// A pinned row (`js/pin`) is drawn where the backend puts it, its class `pinned`, the pin under its number (the mark,
// last in its second line, drawn by the sheets from that class); in the edit mode its pin control stands before its
// trash, and a press on it is no row's. A pin or an unpin of the selected row brings it into view.
import "./breath.js";                                                // one phase for every working mark (no call)
import { openRow } from "./keys.js";                                 // a click: the open, the keys after it
import { chordWord } from "./keymenu.js";                            // a chord as drawn
import * as edit from "./edit.js";                                   // the edit mode: a press, a rename
import * as filter from "./filter.js";                               // the filter's line and its hidden entries
import * as folders from "./filter_folders.js";                      // the folders offered before the rows
import { counts, span } from "./look.js";                            // the look's small builders
import * as head from "./sessions_head.js";                          // the head: its words, its controls, its room
import * as menu from "./sessions_menu.js";                          // the rows' menu: a redrawn row's band
import * as pin from "./pin.js";                                     // the edit mode's pin control; the mark
import { changed } from "./same.js";                                 // what was drawn last
import { makeNativeList } from "./scroll_native.js";               // scrolled by the browser, no thumb drawn
import { viewOf } from "./pane_views.js";                            // a view in the pane: no row drawn selected
import { getState } from "./store.js";                               // the last push, drawn again for a pending press
import { pressed as pendingPress } from "./twice.js";                // a first press of restart
import { drawn } from "./row_words.js";                              // a row's words and marks, one rule
import * as viewRow from "./view_row.js";                             // the agent view's row, first

let problem = null;                                                  // the list's problem, when there is one
let list = null;                                                     // the rows
let region = null;                                                   // `#sessions`, which takes the focus
let wantFocus = false;                                               // asked while the bar was hidden
let rowsEl = null;                                                   // the list's region (`.rows`)
let lastSelected;                                                    // the selection at the last draw (none yet)
let lastPinned = false;                                              // whether that row was pinned at the last draw
let selectedAt = -1;                                                 // its row's index at the last draw
let toReveal = true;                                                 // the selection still to bring into view
let viewLit = false;                                                 // the agent view's row lit at the last draw
let lineOpen = false;                                                // the filter's line open at the last draw
let keep = false;                                                    // brought into view, not scrolled away since
const rowEls = new Map();                                            // a row's key → its element, while listed
const drawnCounts = new WeakMap();                                   // a row's counts element → the counts it shows
const drawnWhere = new WeakMap();                                    // a row → the `folder · ` this module drew in it
let pressed = null;                                                  // the row key under the pointer at its down
let folded = false;                                                  // the view folds the list (as last drawn)
let emptyLine = null;                                                // the line of a list with no own session

/**
 * Build this module's part of the page inside its region, once.
 * @param {HTMLElement} el the region of index.html named in this file's first line
 */
export function mount(el) {
  region = el;                                                       // kept for `focus`
  el.tabIndex = 0;                                                   // focus in the bar: the key map applies
  problem = document.createElement("div");                           // said, never hidden
  problem.className = "problem";                                     // yellow, raw on hover
  const rows = document.createElement("div");                        // the list itself
  rows.className = "rows";                                           // fills what is left
  el.append(head.build(() => folded), filter.line(), problem, rows);  // in the region; the filter's line
  emptyLine = Object.assign(document.createElement("div"), { className: "empty-own", hidden: true });  // no own session
  problem.after(emptyLine);                                          // where the rows would be, under the problem
  list = makeNativeList(rows);                                       // scrolled by the browser; keys reveal
  rowsEl = rows;                                                     // read for `list-overflow` (js/scroll_native)
  rows.addEventListener("pointerdown", (ev) => { pressed = ev.button === 0 ? keyAt(ev) : null; });  // by key
  rows.addEventListener("pointerup", (ev) => {                       // the same row under it: a press
    const key = ev.button === 0 ? keyAt(ev) : null;                  // the row under the pointer now
    const onName = !!(ev.target instanceof Element && ev.target.closest(".name"));  // on its name (selects there too)
    if (key !== null && key === pressed) pressRow(key, onName);      // a press on that row
    pressed = null;                                                  // used
  });
  rows.addEventListener("dblclick", (ev) => {                        // a double press: on a name, the rename
    const key = keyAt(ev);                                           // its row as a press takes it; none in a field
    if (key !== null && key !== viewRow.KEY && ev.target instanceof Element && ev.target.closest(".name")) {
      edit.doublePress(key);                                         // on or off; the view's row is never renamed
    }
  });
  new ResizeObserver(() => follow(keep)).observe(rows);              // a new room: a selection to show, or kept
  rows.addEventListener("wheel", () => { keep = false; }, { passive: true });  // the person scrolls: the place is theirs
  window.addEventListener("resize", () => { keep = false; });        // a new window keeps the place, as always
  document.addEventListener("ade:twice", () => { if (getState()) render(getState()); });  // a pending press changed
  document.addEventListener("ade:edit-armed", () => { if (getState()) render(getState()); });  // a row's control
  document.addEventListener("ade:folders", (event) => {              // the filter's rest turned, or ↓ left the offer
    if (event.detail === "reveal") toReveal = true;                  // onto the row selected already: into view
    if (getState()) render(getState());                              // drawn now
  });
}

/**
 * Draw the pushed state; called at every push. Nothing is decided here.
 * @param {object} state `model/state.State`
 */
export function render(state) {
  head.draw(state);                                                  // the count, «n need you»
  filter.render(state);                                              // the line, while the view holds a text
  drawFold(state.view.collapsed.includes("sessions"));               // the label folded the list, or not
  drawProblem(state.rows_problem);                                   // the list failed or changed shape
  drawEmpty(state);                                                  // no own session, and nothing failed
  const held = pendingPress();                                       // a first press waiting for its second
  const runs = held && Object.values(state.keys).includes(held.value);  // a value the key map runs (`restart`), not `bring`
  const rows = shownRows(state);                                     // all, or the filter's
  const lit = viewOf(state) ? null : state.view.selected;            // none drawn selected while a view runs
  const views = rows.map((row, i) => drawn(row, row.key === lit,     // what each row shows
    runs && held.row === row.key ? pendingWords(state.keys, held.value) : edit.armedRow() === row.key
      ? edit.armedWords() : "", rows === state.rows ? 0 : i + 1));    // a pending `d`; a control pressed once
  const extra = filter.hiddenRows(state);                            // the history's matches, under the rows
  const agents = viewRow.drawn(state);                               // the agent view's row, or null
  if (changed("sessions.rows", [views, state.search, agents, folders.offer(state)])) {  // a row, or the offer drawn,
                                                                     // changed (the offer reads the line too)
    const first = agents ? [menu.row(viewRow.element(agents), viewRow.KEY)] : [];  // first, before every session row
    list.setRows([...first, ...folders.elements(state), ...views.map(patched), ...extra]);  // the offer, then the rows
    for (const key of [...rowEls.keys()]) if (!rowEls.get(key).isConnected) rowEls.delete(key);  // rows gone
  }
  if (state.view.filter !== null && !lineOpen) {                     // the line opened: the list from its top,
    list.reveal(0);                                                  // the offer first in view
    keep = false;                                                    // the selection no longer held in view at the
  }                                                                  // room the line itself takes
  lineOpen = state.view.filter !== null;                             // for the next draw
  const pinnedNow = state.rows.some((row) => row.key === state.view.selected && row.pinned);  // the selected row's pin
  if (state.view.selected !== lastSelected || pinnedNow !== lastPinned) toReveal = true;  // a new selection, or it
  lastPinned = pinnedNow;                                            // moved by a pin: to bring into view
  if (agents && agents.lit && !viewLit) toReveal = true;             // the view's row lit now: the list's top
  viewLit = Boolean(agents && agents.lit);                           // for the next draw
  lastSelected = state.view.selected;                                // for the next draw
  const at = rows.findIndex((row) => row.key === lastSelected);      // its row, when drawn
  const before = (agents ? 1 : 0) + folders.count(state);            // the view's row, the offer: before the rows
  selectedAt = viewLit ? 0 : at < 0 ? at : at + before;              // in the list's elements
  follow();                                                          // in view, when it moved
  if (wantFocus && !document.getElementById("bar").hidden) focus();  // shown for real now (a peek: not)
}

/**
 * A press on a row: the agent view's row presses itself, the list's keys first (never `edit.press`: in the edit mode
 * it sends nothing); a session row is selected in the edit mode, else opened as ↵ opens it. Either way the filter's
 * highlight ends first (`filter.pressed`).
 * @param {string} key the row pressed
 * @param {boolean} onName the press was on its name
 */
function pressRow(key, onName) {
  filter.pressed();                                                  // the filter's highlight, if any, ends
  if (key === viewRow.KEY) { focus(); return viewRow.press(); }      // the view's own; the pane may take the keys
  if (!edit.press(key, onName)) { openRow(key); focus(); }           // ↵'s, outside the mode
}

/**
 * Bring the selected row into view at the first draw and when the selection changed since the last draw (a click, an
 * arrow, a selection made elsewhere); a push that leaves the selection where it was never moves the list. A
 * selection made while every row fits (the panels re-rooting after a click, the bar hidden) waits, here
 * and at each new room of the list, until the list scrolls: only then is there a place to bring it to. Which
 * selection is still to show is this page's own. A selection brought into view stays in view at a new room of the list
 * (the bar's split follows the other sections' contents, which arrive after the selection) until the person scrolls
 * or the window changes size (the place is kept then, as it always was).
 * @param {boolean} [kept] a new room, the selection kept in view since it was brought there
 */
function follow(kept = false) {
  if (!(toReveal || kept) || selectedAt < 0 || region.offsetParent === null) return;  // nothing to show, not listed,
                                                                     // bar hidden
  if (folded) return;                                                // folded: shown once the list is back (its size)
  if (!rowsEl.classList.contains("list-overflow")) return;           // every row in view: it waits
  list.reveal(selectedAt);                                           // wholly in view
  toReveal = false; keep = true;                                     // until the selection moves again; kept in view
}

/**
 * Put the keyboard focus in the list (the key map then applies). Asked while the bar is hidden (the reserved
 * chord sends `unfold`, whose state arrives a moment later), it is taken once the list is drawn on screen.
 */
export function focus() {
  if (!region) return;                                               // not mounted
  wantFocus = region.offsetParent === null;                          // hidden: a hidden element takes no focus
  if (!wantFocus) region.focus();                                    // `js/keys` reads keys outside the terminal
}

/**
 * The fold as the view holds it: the section gives its room away (`#sessions.collapsed`, bar.css) and its rows and
 * `… n more` are hidden; the head stays. Unfolded, the list lays itself out again where it was (its size observed).
 * @param {boolean} on the view folds the list
 */
function drawFold(on) {
  if (on === folded) return;                                         // drawn already
  folded = on;                                                       // as the view says
  region.classList.toggle("collapsed", on);                          // its room to the others
  rowsEl.hidden = on;                                                // the rows and their hint
}

/**
 * The list's problem, said as written, the raw output on hover; nothing when there is none. A problem of kind `claude`
 * is Claude Code's verdict: its line alone, the list may well have been read.
 * @param {object|null} p `model/state.Problem`
 */
function drawProblem(p) {
  set(problem, "hidden", !p);                                        // only when there is one
  const verdict = p && p.kind === "claude";                          // absent, too old, not logged in
  set(problem, "textContent", !p ? "" : verdict ? p.message : `the list could not be read (${p.kind}): ${p.message}`);
  set(problem, "title", p && p.raw ? p.raw : "");                    // the raw output, on hover
}

/**
 * The line of a list with no own session: one dim line, never while the list could not be
 * read (a failure is said, never drawn as an empty state); the chord is the key map's.
 * @param {object} state `model/state.State`
 */
function drawEmpty(state) {
  const none = state.rows.length === 0 && !state.rows_problem;      // nothing own, and the list was read
  set(emptyLine, "hidden", !none);                                   // drawn only then
  const key = chordWord(state.keys, "page:new") || "+";              // the new-session panel's chord
  set(emptyLine, "textContent", none ? `no session here yet · ${key} starts one, or opens one that runs elsewhere` : "");
}

/**
 * The words a pending first press draws in place of its row's words: `r again to restart · esc`.
 * @param {object} keys `state.keys`
 * @param {string} value the value pressed once (`restart`)
 * @returns {string} the page's own words
 */
function pendingWords(keys, value) {
  return `${chordWord(keys, value)} again to ${value} · esc`;        // the chord as the menu draws it
}

/**
 * The element of one row, the one kept for its key patched in place (only its parts that changed), or a new one.
 * @param {object} v what the row shows (`drawn`)
 * @returns {HTMLElement} the row, placed by the list
 */
function patched(v) {
  let el = rowEls.get(v.key);                                        // kept since the last push
  if (!el) {                                                         // a new row
    el = document.createElement("div");                              // one row, two lines
    el.dataset.key = v.key;                                          // read by the list's listener and the harness
    const where = span("where");                                     // the folder, then the words
    where.append(document.createTextNode(""), span("words"), span("waited"), span("pending"));  // its four parts
    el.append(line(span("num"), span("name"), span("dot"), pin.pinControl(v.key), edit.rowControl(v.key)),  // the
      line(where, counts(null), pin.pinMark()));                     // two lines; the edit mode's controls after the
                                                                     // dot; the pin's mark last, out of the flow
    rowEls.set(v.key, el);                                           // kept
  }
  const [first, second] = el.children;                               // the two lines
  const [num, name, dot, pinned] = first.children;                   // `n.`, the name, the dot, the pin control
  const [where, sums] = second.children;                             // `folder · words`, the counts
  set(el, "className", v.cls); set(el, "title", v.title);            // inverse, still; the raw values
  menu.row(el, v.key);                                               // its band back while its menu is open
  set(num, "textContent", v.num);                                    // line 1
  pin.drawControl(pinned, v.pinned);                                 // «Pin …» or «Unpin …»
  if (edit.renaming() !== v.key) set(name, "textContent", v.name);   // a field in its place survives a push
  set(dot, "className", v.dotCls); set(dot, "textContent", v.dot);   // its dot
  if (drawnWhere.get(el) !== v.where) {                              // the folder changed (a layer's own start of
    drawnWhere.set(el, v.where);                                     // the line, drawn after, is left alone)
    where.firstChild.data = v.where;                                 // the folder
    delete el.dataset.plainWhere;                                    // the plain line an installed layer kept is stale
  }
  const [words, waited, pending] = where.children;                   // the words; how long; a pending press
  set(words, "className", v.wordsCls); set(words, "textContent", v.words);  // orange: needs you
  set(words, "hidden", !!v.pending);                                 // a pending press takes the words' place
  set(waited, "textContent", v.waited); set(waited, "hidden", !v.waited || !!v.pending);  // an element of its own
  set(pending, "textContent", v.pending); set(pending, "hidden", !v.pending);  // `r again to restart · esc`
  if (JSON.stringify(drawnCounts.get(sums) || null) !== JSON.stringify(v.counts)) {  // the counts changed
    const fresh = counts(v.counts);                                  // `+n,-n`
    drawnCounts.set(fresh, v.counts);                                // what it shows
    sums.replaceWith(fresh);                                         // in its place
  }
  return el;                                                         // placed by the list
}

/**
 * Set one property only when it differs (a write of the same value is still a change of the page).
 * @param {object} target an element or a text node
 * @param {string} name the property
 * @param {*} value its value
 */
function set(target, name, value) {
  if (target[name] !== value) target[name] = value;                  // only what changed
}

/**
 * The row key under the pointer, or null.
 * @param {PointerEvent} ev the press or its release
 * @returns {string|null} the row's key
 */
function keyAt(ev) {
  const hit = document.elementFromPoint(ev.clientX, ev.clientY);     // what is under the pointer now
  const row = hit && !hit.closest(`input, .row-act, .${pin.CONTROL}`) && hit.closest("#sessions .row");  // its row; a
                                                                     // field's or a row control's press is no row's
  return row ? row.dataset.key : null;                               // by key, whatever was redrawn
}

/**
 * One line of a row: its parts side by side.
 * @param {...HTMLElement} parts left to right
 * @returns {HTMLElement} the line
 */
function line(...parts) {
  const el = document.createElement("div");                          // a line
  el.className = "line";                                             // one row of text
  el.append(...parts);                                               // in order
  return el;                                                         // placed by the caller
}


/**
 * The rows drawn: every pushed row, or, while the filter's line is open, those of its results in their order
 * (the backend decides which: `state.search.keys`).
 * @param {object} state `model/state.State`
 * @returns {object[]} the rows to draw
 */
function shownRows(state) {
  if (state.view.filter === null) return state.rows;                 // the whole list
  const byKey = new Map(state.rows.map((row) => [row.key, row]));    // each row by its key
  return state.search.keys.map((key) => byKey.get(key)).filter(Boolean);  // the results, as pushed
}
