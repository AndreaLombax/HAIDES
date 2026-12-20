// The history, a panel of its own (chosen on pictures): the hidden sessions as the backend answers `history` when
// the panel opens (the last
// hidden first, fifty at most), in the pane's place as the three other panels. Opened by its control in the Sessions
// head (`headControl`, lit while the panel is open) and by `h` (`page:history`, `js/keys`); closed by Esc, by its
// control, and by whatever closes a panel (`js/panels`); another panel taking the centre lets it go
// (`ade:panel-shown`), as the settings and help panels do.
// Drawn: a dim head (at its right, while a row is listed, «forget all»: pressed twice as a row's forget, its pending
// words «again to forget all · esc» in place of the head's note, then `forget-all` once, every row the history lists
// forgotten), one box of rows, each `name · folder · since` (the name strong, the rest dim) and under it its
// first prompt's opening words (dim; in `text` on the highlighted row), at the right two controls: restore (one press)
// and forget (pressed twice: its pending press this module's own, five seconds, «again to forget · esc» in place of
// the prompt: a push redraws the list and must not cancel it). The highlighted row is drawn by the
// panels' one chosen rule (panel.css). As many whole rows as the panel's height allows, never fewer than five, the
// rest under `… n more` (`js/scroll`). With none, one dim line.
// Its keys: on open the focus is in the list and its first row highlighted; ↑ ↓ move (held at the ends); ↵ restores
// the highlighted row and the panel closes, the keys to the session; after a forget the highlight stays where the row
// was (on its predecessor at the end); Esc cancels a pending press, else closes the panel, the keys to the list. Its
// keydown stops every key but the window's chords, so that no key reaches the key map.
import { sendCommand } from "./api.js";                              // the one way out
import { historyRow } from "./history_row.js";                       // a row of conversations, shared
import { chordOf } from "./keys.js";                                 // a key's name in the key map
import { refused, say } from "./keymenu.js";                         // an answer the person should read
import { control, icon, span } from "./look.js";                     // the look's small builders
import { makeList } from "./scroll.js";                              // clipped, `… n more`
import { getState } from "./store.js";                               // the window's chords
import { WAIT_MS } from "./twice.js";                                // a second press's five seconds

const LEAST = 5;                                                     // rows in sight, never fewer
const ACTS = { restore: "rotate-ccw", trash: "trash" };            // a row's control → its drawing
const ALL = "all";                                                   // the head's «forget all», as a pending press
const NOTE = "the last first", ALL_WORDS = "again to forget all · esc";  // the head's note; its pending words
let region = null;                                                   // `#panel`, while this panel is open
let parts = null;                                                    // the panel's elements, while open
let entries = [];                                                    // the hidden sessions, as answered
let at = -1;                                                         // the highlighted row; -1: none
let pending = null;                                                  // {sid, timer}: a first press of forget
let lit = null;                                                      // the head's control, lit while open
const watch = new ResizeObserver(() => fit());                      // the panel's height, observed while open

document.addEventListener("ade:panel-shown", (event) => {            // another panel took the centre
  if (region && event.detail !== null && event.detail !== "history") letGo();  // this one is gone
});

/**
 * The control of the Sessions head (`js/sessions_head` places it after the pencil): opens the panel, or closes it.
 * @returns {HTMLElement} the control
 */
export function headControl() {
  lit = control(icon("rotate-ccw-clock"), "History: the hidden sessions (h)", () => (region ? close() : ask()));  // a toggle
  lit.classList.add("history-ctl");                                  // named for the sheet and the checks
  return lit;                                                        // placed by `js/sessions`
}

/**
 * Show the panel over the centre pane, its list holding the keys (which panel is open is local to the page).
 * @param {HTMLElement} el the `#panel` region
 */
export function open(el) {
  clearTimeout(pending && pending.timer);                            // a panel of before: nothing pending
  entries = []; at = -1; pending = null;                             // fresh
  region = el;                                                       // the panel's place
  parts = build();                                                   // its elements
  region.replaceChildren(parts.box);                                 // drawn
  region.hidden = false;                                             // shown
  showTitle("history", "History");                                   // it takes the centre and names it
  if (lit) lit.classList.add("on");                                  // the head's control lit
  parts.box.focus();                                                 // the keys in the panel until the answer
  load();                                                            // the backend's answer, then the list's keys
}

/**
 * Hide the panel and give the centre pane back. Its own Esc and control give the keys to the list; after a restore,
 * to the session (`toSession`); an action that leaves for something else (`js/panels`) moves no focus.
 * @param {boolean} [focus] give the focus back (left out: yes)
 * @param {boolean} [toSession] to the terminal instead of the list
 * @returns {boolean} whether it was open
 */
export function close(focus = true, toSession = false) {
  if (!region) return false;                                         // not open
  region.hidden = true;                                              // gone
  region.replaceChildren();                                          // nothing left behind
  showTitle(null, "");                                               // the centre comes back
  letGo();                                                           // closed
  const where = toSession ? "terminal" : "list";                     // the session after a restore, else the list
  if (focus) document.dispatchEvent(new CustomEvent("ade:focus", { detail: where }));  // back
  return true;                                                       // it was open
}

/**
 * Ask the page to open this panel (`js/main` routes it, closing the one open).
 */
function ask() {
  document.dispatchEvent(new CustomEvent("ade:panel", { detail: "history" }));  // routed by `js/main`
}

/**
 * Forget the panel's elements and its pending press; the head's control unlit.
 */
function letGo() {
  clearTimeout(pending && pending.timer);                            // nothing pending any more
  if (region) watch.unobserve(region);                               // no longer measured
  region = parts = pending = null;                                   // gone
  if (lit) lit.classList.remove("on");                               // unlit
}

/**
 * The panel's elements: the head, the box of rows (its `… n more` under it), the empty line, the rule, the foot.
 * @returns {object} the elements by name
 */
function build() {
  const box = div("panel-history");                                  // one centred column
  box.tabIndex = -1;                                                 // holds the keys while nothing is listed
  box.addEventListener("keydown", onKey);                            // the panel's own: never the key map's
  const list = div("history-list");                                  // the box of rows
  list.tabIndex = -1;                                                // takes the keys; no stop for Tab
  const rows = makeList(list);                                       // clipped, `… n more`
  const more = list.querySelector(".list-more");                     // the hint, drawn under the box
  const empty = div("history-empty");                                // one dim line while none is hidden
  empty.textContent = "nothing hidden: a hidden session waits here";  // the picture's words
  const head = div("field-head");                                    // the panel's head vocabulary
  const note = span("history-note", NOTE);                           // the note, or the pending words
  const all = control(withIcon("trash", "forget all"), "Forget every hidden session listed here for good (pressed "
    + "twice): Claude Code's own delete for those it still lists; no conversation's file is deleted", () => press(ALL));
  all.classList.add("history-forget-all");                           // named for the sheet and the checks
  all.addEventListener("mousedown", (ev) => ev.preventDefault());    // the list keeps the keys
  head.append(span("history-head", "Hidden sessions"), note, all);   // name | note, the control at the right
  const foot = div("history-foot");                                  // the keys, and what forget does
  foot.append(span("", "↵ restore · esc close"), span("", "forget, pressed twice, removes it for good"));
  box.append(head, list, more, empty, div("rule rule-last"), foot);   // the picture's order
  watch.observe(region);                                             // a new height: as many rows as fit
  return { box, list, rows, empty, note, all };                      // by name
}

/**
 * Ask for the history and draw it.
 */
function load() {
  sendCommand("history").then((answer) => {                          // the last hidden first
    if (!parts) return;                                              // the panel closed meanwhile
    if (!answer.ok) return say(refused("history", answer.error));    // said
    entries = answer.result;                                         // as answered
    at = entries.length ? Math.max(0, Math.min(at, entries.length - 1)) : -1;  // the first, or the one kept
    draw();                                                          // drawn
    const here = document.activeElement;                             // where the keys are now
    if (!here || here === document.body || parts.box.contains(here)) (entries.length ? parts.list : parts.box).focus();
  });
}

/**
 * The rows as answered, the highlighted one by the panels' chosen rule, a pending press in place of its prompt; the
 * dim line with none.
 */
function draw() {
  if (!parts) return;                                                // closed
  parts.empty.hidden = entries.length > 0;                           // one dim line, or the rows
  parts.list.hidden = parts.all.hidden = entries.length === 0;       // and nothing else: no row, no «forget all»
  parts.note.textContent = pending && pending.sid === ALL ? ALL_WORDS : NOTE;  // its first press, or the note
  parts.rows.setRows(entries.map((e, i) => row(e, i)));              // made again: the answer is short
  fit();                                                             // as many rows as the panel's height allows
  if (at >= 0) parts.rows.reveal(at);                                // the highlighted one in sight
}

/**
 * As many whole rows in sight as the panel's height allows, never fewer than five: the panel's free height over one
 * row's (the rows are all two lines high), set on the list as `--history-rows` (`edit.css` bounds the box by it).
 */
function fit() {
  if (!parts || !parts.list.isConnected) return;                     // closed
  const first = parts.list.querySelector(".history-row");            // one row, for its height
  if (!first) return;                                                // none: nothing to bound
  const body = parts.list.querySelector(".list-body");               // the rows' room
  const css = getComputedStyle(region);                              // the panel's padding
  const free = region.clientHeight - parseFloat(css.paddingTop) - parseFloat(css.paddingBottom)
    - (parts.box.getBoundingClientRect().height - body.getBoundingClientRect().height);  // what the rows may take
  const n = Math.max(LEAST, Math.floor((free + 0.5) / first.getBoundingClientRect().height));  // whole rows
  if (parts.list.style.getPropertyValue("--history-rows") !== String(n)) parts.list.style.setProperty("--history-rows", String(n));
}

/**
 * One row: `name · folder · since`, under it the first prompt or the pending press's words, at the right restore and
 * forget.
 * @param {object} e `model/history_state.HiddenState`
 * @param {number} i its place
 * @returns {HTMLElement} the row
 */
function row(e, i) {
  const waiting = pending && pending.sid === e.session_id;           // its first press pending
  const acts = div("history-acts");                                  // the two controls, at the right
  acts.append(act("restore", "Restore it: back at its place in the list, selected", () => restore(e.session_id)),
    act("trash", "Forget it for good (pressed twice): Claude Code's own delete when it still lists it; no "
      + "conversation's file is deleted", () => press(e.session_id)));  // restore; forget
  const el = historyRow(e, i === at, acts, waiting ? "again to forget · esc" : null);  // the pending words, or the prompt
  el.addEventListener("click", () => highlight(i));                  // a press on the row highlights it
  return el;                                                         // placed by the list
}

/**
 * A row's control: its icon, its words in its hint; a press on it is not the row's.
 * @param {string} name `restore` or `trash`
 * @param {string} title its hint
 * @param {function(): void} onPress what it does
 * @returns {HTMLElement} the control
 */
function act(name, title, onPress) {
  const el = control(icon(ACTS[name]), title, (ev) => { ev.stopPropagation(); onPress(); });  // not the row's
  el.classList.add(`history-${name}`);                               // named for the sheet and the checks
  el.addEventListener("mousedown", (ev) => ev.preventDefault());     // the list keeps the keys
  return el;                                                         // placed in the row
}

/**
 * Highlight the row `i` and keep the keys in the list.
 * @param {number} i the row
 */
function highlight(i) {
  at = i;                                                            // the one
  draw();                                                            // drawn
  if (parts && entries.length) parts.list.focus();                   // the keys here
}

/**
 * The panel's keys: ↑ ↓ move, ↵ restores, Esc cancels a pending press or closes; every key but the window's chords
 * stops here.
 * @param {KeyboardEvent} event the key
 */
function onKey(event) {
  const chord = chordOf(event), state = getState();                  // its name; the chords the page keeps
  if (chord && state && state.window_keys.includes(chord)) return;   // the reserved chord, the zoom: as anywhere
  event.stopPropagation();                                           // never the key map's
  if (event.key === "Escape") { event.preventDefault(); return pending ? cancel() : close(); }  // in that order
  if (event.key === "Enter") { event.preventDefault(); return at >= 0 && restore(entries[at].session_id); }
  if (event.key !== "ArrowUp" && event.key !== "ArrowDown") return;  // nothing else is the history's
  event.preventDefault();                                            // a row, not the page
  if (!entries.length) return;                                       // nothing to move over
  at = Math.max(0, Math.min(entries.length - 1, at + (event.key === "ArrowDown" ? 1 : -1)));  // held at the ends
  draw();                                                            // highlighted
}

/**
 * `restore`: the entry back at its place, selected (woken when asleep); the panel closes once it is, the keys to the
 * session.
 * @param {string} sid the conversation's id
 */
function restore(sid) {
  sendCommand("restore", { session_id: sid }).then((answer) => {     // never a start
    if (answer.ok) return close(true, true);                         // the list shows it, selected
    say(refused("restore", answer.error));                           // said; the panel stays
  });
}

/**
 * A press of a row's forget control, or of the head's «forget all» (`ALL`): the second within five seconds sends
 * `forget` (or `forget-all`) once, a first only says what to press. After a forget the highlight stays where the row
 * was.
 * @param {string} sid the conversation's id, or `ALL`
 */
function press(sid) {
  if (pending && pending.sid === sid) {                              // its second press
    cancel();                                                        // spent
    at = entries.findIndex((e) => e.session_id === sid);             // the highlight takes its place (none: -1)
    (sid === ALL ? sendCommand("forget-all") : sendCommand("forget", { session_id: sid })).then((answer) => {
      if (!answer.ok) say(refused(sid === ALL ? "forget-all" : "forget", answer.error));  // said
      else if (sid === ALL && answer.result.failed.length) say(refused("forget-all", answer.result.failed
        .map((f) => f.error).join(" · ")));                          // those Claude Code refused, in its words
      load();                                                        // the history as it is now; `at` kept
    });
    return;                                                          // sent once
  }
  clearTimeout(pending && pending.timer);                            // another row's pending press goes
  pending = { sid, timer: setTimeout(cancel, WAIT_MS) };             // five seconds
  draw();                                                            // its words drawn
  if (parts && entries.length) parts.list.focus();                   // Esc reaches it
}

/**
 * Forget the pending press, if any.
 */
function cancel() {
  if (!pending) return;                                              // nothing pending
  clearTimeout(pending.timer);                                       // its time too
  pending = null;                                                    // forgotten
  draw();                                                            // its prompt back
}

/**
 * Say which panel takes the centre: the line over the session hides its tabs and shows the title at their place.
 * @param {string|null} name the panel, or null when it closes
 * @param {string} title the words over the panel
 */
function showTitle(name, title) {
  const pane = document.getElementById("pane");                      // the centre
  pane.classList.toggle("panel-open", name !== null);                // it takes the centre (centre.css)
  if (name) pane.dataset.panel = name; else delete pane.dataset.panel;  // read by `js/topline`
  document.getElementById("pane-title").textContent = title;         // over the panel, in the tab row
  document.dispatchEvent(new CustomEvent("ade:panel-shown", { detail: name }));  // the line and the others draw again
}

/**
 * An icon and its word side by side (`.with-icon`), as a control with a word shows them.
 * @param {string} name a key of `look.ICONS` (Lucide's name)
 * @param {string} word the word after it
 * @returns {HTMLElement} the face of the control
 */
function withIcon(name, word) {
  const el = span("with-icon");                                      // side by side (gap 6)
  el.append(icon(name), word);                                       // the icon, then the word
  return el;                                                         // given to `look.control`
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
