// The session rows' menu (the person: «an user may expect the same thing for the sessions: a basic menu with new,
// rename, archive/delete or history that opens the respective functionalities»): which entries a target gets and what
// each does, through the functions and the events that already exist; drawn by `js/popup_menu`. A right press on a
// target opens its menu at the pointer; the Menu key and Shift+F10 open the menu of the target under the pointer
// while the keys are in the lists and no field has them (a row at its left edge under it, the ground under the last
// row). The targets: a session row «Pin» (or «Unpin») · «Rename» · «Remove» ‖ «New session in <folder>» · «History»;
// a row with no conversation id (keyed by its process) «New session in <folder>» · «History» alone; the list's ground
// (a press on `.rows` or `.list-body` itself, under the last row) «New session» · «History»; the agent view's row
// (`js/view_row`) «Remove» ‖ «New session» · «History». A listed row with no folder keeps «New session» (the panel).
// Nothing on the filter's lines, the empty list's line, the problem, the `… n more` hint, a row's own
// control (its trash, its pin), a rename field or the head (the browser's menu stays kept by `js/context_menu`, but
// over the field). «Pin» pins the row in one press, «Unpin» puts a pinned row back at its place (`pin.pinAct`, the
// edit mode's control's path). «Rename» is a double press on the
// name (`edit.doublePress`), the edit mode left as it is; «New session» and «History» ask for their panel
// (`ade:panel`), as `+` and `h` do, never the clock's toggle; «New session in <folder>» starts one more session in the
// row's folder in one press (`js/start_here`: its words, cut at 24 characters, and its start; the same in the edit
// mode); «Remove» is pressed twice: the first sends nothing and
// reads «again to remove · esc», the second within `WAIT_MS` sends the row's own act (`edit.removeAct`,
// `viewRow.removeAct`: the trash's path), and after `WAIT_MS` it reads «Remove» again. That pending press belongs to
// one opening: every close forgets it. A right press never opens or selects a session. The row keeps its band while
// its menu is open (`menu-open`, accent.css), put back by `row` on a row a push redrew; a push in which the row is no
// longer listed, and a wheel turn over the list, close the menu.
import * as edit from "./edit.js";                                   // a rename; a session's remove
import { where } from "./keys_here.js";                              // where the keys go now
import * as pin from "./pin.js";                                     // a session's pin; its control's class
import * as popup from "./popup_menu.js";                            // the menu at a point
import * as startHere from "./start_here.js";                        // a start in a row's folder
import { getState, subscribe } from "./store.js";                    // the rows as pushed
import { WAIT_MS } from "./twice.js";                                // a second press's five seconds
import * as viewRow from "./view_row.js";                            // the agent view's row: its key, its remove

const MARK = "menu-open";                                            // the class of the row whose menu is open
const FIELD = "input, textarea, [contenteditable]";                  // where the Menu key stays the field's
const REMOVE = "Remove";                                             // the two-press entry's words
const AGAIN = "again to remove · esc";                               // its words after the first press (the trash's)
const s = { held: null, armed: false, timer: null };                 // the open menu's target; its pending press

/**
 * Listen for a right press on the list, the Menu key, Shift+F10 and a wheel turn over the list; follow every push.
 */
export function mount() {
  document.getElementById("sessions").addEventListener("contextmenu", onPress);  // a right press in the list
  window.addEventListener("keydown", onKey, true);                   // before the key map (it names neither key)
  document.addEventListener("wheel", onWheel, { capture: true, passive: true });  // the list scrolled under it
  subscribe(follow);                                                 // a row no longer listed
}

/**
 * A row drawn (`js/sessions`, after its class is written): its band put back while its menu is open.
 * @param {HTMLElement} el the row
 * @param {string} key its key
 * @returns {HTMLElement} the row, for the caller's list
 */
export function row(el, key) {
  if (s.held && s.held.key === key) el.classList.add(MARK);          // redrawn while its menu is open
  return el;                                                         // placed by the caller
}

/**
 * What a press on `el` targets: a row's key, the ground (key null), or null for no menu.
 * @param {EventTarget} el where it landed
 * @returns {?{key: ?string}} the target
 */
function target(el) {
  if (!(el instanceof Element) || el.closest(FIELD) || el.closest(`.row-act, .${pin.CONTROL}`)) return null;  // a field's,
                                                                     // a row control's
  const line = el.closest("#sessions .row");                         // a session row, or the agent view's
  if (line) return line.dataset.key ? { key: line.dataset.key } : null;  // by key, never its element
  return el.matches("#sessions .rows, #sessions .list-body") ? { key: null } : null;  // the ground itself
}

/**
 * A right press in the list: the target's menu at the pointer, the browser's own menu kept; elsewhere nothing.
 * @param {MouseEvent} event the `contextmenu`
 */
function onPress(event) {
  const held = target(event.target);                                 // a row, the ground, or none
  if (!held) return;                                                 // `js/context_menu` keeps the browser's
  event.preventDefault();                                            // never the browser's menu
  openAt(held, { x: event.clientX, y: event.clientY }, false);       // at the pointer
}

/**
 * Open the target's menu: inside the peeked bar when the bar is peeked; the row banded.
 * @param {{key: ?string}} held the target
 * @param {{x: number, y: number}} at the corner wanted
 * @param {boolean} keyboard opened by a key: its first entry lit
 */
function openAt(held, at, keyboard) {
  const bar = document.getElementById("bar");                        // the left bar
  const within = bar && bar.classList.contains("peek") ? bar.getBoundingClientRect() : undefined;  // a peek's box
  popup.open(entries(held.key), at, { within, keyboard, onClose: drop });  // the one before closes first
  s.held = held;                                                     // after: the close before forgot its own
  for (const el of document.querySelectorAll("#sessions .row[data-key]")) {  // the drawn rows
    if (held.key !== null && el.dataset.key === held.key) el.classList.add(MARK);  // its band, while open
  }
}

/**
 * The entries of a target, in their fixed order: an act the target cannot take is left out.
 * @param {?string} key the row's key, or null for the ground
 * @returns {Array<?object>} the entries; `null` is the rule
 */
function entries(key) {
  const history = { label: "History", run: () => panel("history") }; // as `h` asks for it
  const panels = [{ label: "New session", run: () => panel("new") }, history];  // as `+` asks for it
  if (key === null) return panels;                                   // the ground
  const remove = { label: REMOVE, room: AGAIN, stay: true, run: (relabel) => pressRemove(key, relabel) };
  if (key === viewRow.KEY) return [remove, null, ...panels];         // never renamed
  const listed = (getState() ? getState().rows : []).find((r) => r.key === key);  // as last pushed
  const here = listed && listed.folder                               // its folder known: a start there, in one press
    ? [{ label: startHere.label(listed.folder), run: () => startHere.start(listed) }, history] : panels;
  if (!listed || !listed.session_id) return here;                    // no conversation id: neither act
  const pinned = Boolean(listed.pinned);                             // as last pushed
  const pinning = { label: pinned ? "Unpin" : "Pin", run: () => pin.pinAct(key, !pinned) };  // one press, either way
  return [pinning, { label: "Rename", run: () => edit.doublePress(key) }, remove, null, ...here];  // a session row
}

/**
 * Ask the page for a panel, as `+` and `h` do (`js/main` routes it; History open already stays open).
 * @param {string} name `new` or `history`
 */
function panel(name) {
  document.dispatchEvent(new CustomEvent("ade:panel", { detail: name }));  // routed by `js/main`
}

/**
 * A press of «Remove»: the second within `WAIT_MS` closes the menu and sends the row's act; a first sends nothing and
 * changes the entry's words until the time runs out.
 * @param {string} key the row
 * @param {function(string): void} relabel the entry's words, while the menu is open
 */
function pressRemove(key, relabel) {
  if (s.armed) {                                                     // its second press
    popup.close(true);                                               // the pending press forgotten with it
    return key === viewRow.KEY ? viewRow.removeAct() : edit.removeAct(key);  // the trash's own path
  }
  s.armed = true;                                                    // waiting for its second press
  relabel(AGAIN);                                                    // the trash's words
  s.timer = setTimeout(() => { s.armed = false; relabel(REMOVE); }, WAIT_MS);  // left alone: as it was
}

/**
 * The menu closed, by any path: its pending press forgotten, no row banded.
 */
function drop() {
  clearTimeout(s.timer);                                             // its time too
  Object.assign(s, { held: null, armed: false, timer: null });       // nothing open
  for (const el of document.querySelectorAll(`#sessions .row.${MARK}`)) el.classList.remove(MARK);  // unbanded
}

/**
 * The Menu key or Shift+F10 while the keys are in the lists and no field has them: the menu of the row under the
 * pointer, else of the ground under it. Anything else: the key is not touched.
 * @param {KeyboardEvent} event the key
 */
function onKey(event) {
  const plain = !event.ctrlKey && !event.altKey && !event.metaKey;   // no other modifier
  const asked = event.key === "ContextMenu" || (event.key === "F10" && event.shiftKey && plain);  // the two keys
  if (!asked || s.held || where() !== "list") return;                // not ours: the terminal's, the shell's, a panel's
  const active = document.activeElement;                             // a field takes it as its own
  if (active instanceof Element && active.closest(FIELD)) return;    // a rename, the filter's line
  const hovered = document.querySelectorAll("#sessions :hover");     // outermost first
  const el = document.querySelector("#sessions .row:hover") || hovered[hovered.length - 1];  // the row wins
  const held = el ? target(el) : null;                               // a row, the ground, or none
  if (!held) return;                                                 // nothing there: nothing
  event.preventDefault();                                            // the browser's own key
  openAt(held, corner(el, held.key === null), true);                 // its first entry lit
}

/**
 * Where a key opens the menu: a row's left edge under it; for the ground, under the last row (or the list's top).
 * @param {Element} el the row, or the ground
 * @param {boolean} ground the ground's menu
 * @returns {{x: number, y: number}} the corner
 */
function corner(el, ground) {
  const body = document.querySelector("#sessions .list-body");       // the rows
  const last = ground && body ? body.lastElementChild : null;        // the ground starts under it
  const r = (ground ? last || body || el : el).getBoundingClientRect();  // the box it opens by
  return { x: r.left, y: ground && !last ? r.top : r.bottom };       // under it
}

/**
 * A wheel turn over the list closes the menu (its row moves away from it).
 * @param {WheelEvent} event the turn
 */
function onWheel(event) {
  if (s.held && event.target instanceof Element && event.target.closest("#sessions .list-body")) popup.close(true);
}

/**
 * Every push: the menu's row no longer listed (the agent view gone) closes it, with nothing sent.
 * @param {object} state `model/state.State`
 */
function follow(state) {
  const key = s.held ? s.held.key : null;                            // the open menu's row
  if (key === null) return;                                          // none, or the ground's menu
  const there = key === viewRow.KEY ? viewRow.shown(state) : state.rows.some((r) => r.key === key);  // still listed
  if (!there) popup.close(true);                                     // its acts would aim at nothing
}
