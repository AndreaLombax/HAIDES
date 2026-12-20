// A menu at a point (the Files rows' own, `js/files_menu`; the session rows', `js/sessions_menu`): one box fixed over
// the page, its top-left corner at the point given, moved left and/or up by what it needs to stay whole inside a box
// (the window by default, `--s6` from its edges; a peeked bar when the caller says so, the window again when the menu
// does not fit in it). It knows nothing of what its entries do: each comes as `{label, run}`, a rule between two groups
// as `null`; text only. An entry may stay (`stay`): choosing it does not close the menu, and its `run` is handed a
// function that rewrites that entry's words while the menu is open (a press asked twice); its `room`, the longest
// words it will show, is laid out from the start (menu.css), so that the box never changes size. While it is open
// it holds the keys, before the page's other listeners (a window capture listener): ↑ ↓ light an entry and stop at
// the ends, ↵ runs the lit one, Esc closes, a chord of `state.window_keys` closes it and goes on (the key map then acts
// on it, as anywhere), and every other key does nothing. The first entry is lit at a keyboard opening; none at a
// pointer opening until the pointer or an arrow lights one. A press anywhere else (its down, up and click) closes it and
// does nothing more; the `contextmenu` of a right press is never held, so a right press on another row closes this
// menu and opens that row's. The window's blur, a resize and a change of the zoom close it too. The focus goes to the
// box at the opening and back where it was at the closing: the element focused before the press that opened it (read
// at every press by one capture listener, before the press moves the focus) or, at a keyboard opening, the one
// focused then. The caller hears every closing, whatever closed it.
import { chordOf } from "./keys.js";                                 // the key map's name for a key
import { getState, subscribe } from "./store.js";                    // the window's chords; the zoom, as pushed

const PRESSES = ["pointerdown", "pointerup", "mousedown", "mouseup", "click"];  // a press elsewhere, whole
const s = {                                                          // the module's page-local state
  box: null, open: false, items: [], lit: -1,                        // the box; its entries as drawn; the lit one
  back: null, down: null, swallow: false, onClose: null, zoom: null, // the focus to give back; a press elsewhere
};

/**
 * Build the box once; hold the keys and the presses while it is open; follow the zoom.
 */
export function mount() {
  s.box = document.createElement("div");                             // the menu's box
  s.box.className = "popup-menu";                                    // menu.css
  s.box.tabIndex = -1;                                               // takes the focus while open
  s.box.setAttribute("role", "menu");                                // read as a menu
  s.box.hidden = true;                                               // until a menu opens
  s.box.addEventListener("pointerleave", () => light(-1));           // the pointer gone: nothing lit by it
  document.body.append(s.box);                                       // fixed over the page
  document.addEventListener("pointerdown", () => { s.down = document.activeElement; }, true);  // before it moves
  window.addEventListener("keydown", onKey, true);                   // before every other listener of the page
  for (const kind of PRESSES) window.addEventListener(kind, onPointer, true);  // a press elsewhere, consumed whole
  for (const kind of ["blur", "resize"]) window.addEventListener(kind, () => close(true));  // the window moved on
  subscribe(follow);                                                 // a change of the zoom closes it
}

/**
 * Open a menu: its entries drawn, placed at `at`, the focus taken. A menu open already is replaced (the focus to give
 * back stays the first one's).
 * @param {Array<?{label: string, run: function(function(string): void): void, stay?: boolean, room?: string}>} entries
 *   the entries in order; `null` draws a rule; `stay` keeps the menu open at its choice, `room` its longest words
 * @param {{x: number, y: number}} at the box's top-left corner wanted, in the window's pixels
 * @param {{within?: DOMRect, keyboard?: boolean, onClose?: function(): void}} [options] the box to stay inside
 *   (none: the window), a keyboard opening (the first entry lit), what to call at the closing
 */
export function open(entries, at, options = {}) {
  const fresh = !s.open;                                             // a first menu, or one replaced
  const back = fresh ? (options.keyboard || !s.down ? document.activeElement : s.down) : s.back;  // before the press
  close(false);                                                      // the one before, if any, said closed
  s.down = null;                                                     // used: a later press records its own
  s.items = [];                                                      // the entries, in the keys' order
  s.box.replaceChildren(...entries.map((entry) => (entry ? line(entry) : rule())));  // drawn whole
  Object.assign(s, { open: true, back, onClose: options.onClose || null, lit: options.keyboard ? 0 : -1 });
  s.box.hidden = false;                                              // shown, so that it can be measured
  place(at, options.within || null);                                 // whole inside its box
  light(s.lit);                                                      // the first at a keyboard opening, else none
  s.box.focus({ preventScroll: true });                              // the keys come here
}

/**
 * Close the menu: its box hidden and emptied; the focus given back when `back`; the caller told.
 * @param {boolean} [back] give the focus back where it was
 */
export function close(back = true) {
  if (!s.open) return;                                               // closed already
  s.open = false;                                                    // from now on
  s.box.hidden = true;                                               // gone
  s.box.replaceChildren();                                           // nothing of it left in the page
  const was = s.back, told = s.onClose;                              // the focus before; who listens
  Object.assign(s, { items: [], lit: -1, back: null, onClose: null });  // used
  if (back && was && was.isConnected && typeof was.focus === "function") was.focus({ preventScroll: true });
  if (told) told();                                                  // the caller's own state follows
}

/**
 * One entry: its words; the pointer over it lights it, a click runs it; a staying entry's longest words laid out too.
 * @param {{label: string, run: function(function(string): void): void, stay?: boolean, room?: string}} entry the entry
 * @returns {HTMLElement} the line
 */
function line(entry) {
  const at = s.items.length;                                         // its place in the keys' order
  const el = document.createElement("div");                          // one line
  el.className = "popup-line";                                       // raised when lit (menu.css)
  el.setAttribute("role", "menuitem");                               // read as an entry
  el.textContent = entry.label;                                      // as worded
  if (entry.room) el.dataset.room = entry.room;                      // its longest words take their room (menu.css)
  el.addEventListener("pointermove", () => { if (s.lit !== at) light(at); });  // under the pointer: lit
  el.addEventListener("click", () => choose(at));                    // inside the click: the act's gesture
  s.items.push({ el, run: entry.run, stay: !!entry.stay });          // in order
  return el;                                                         // placed by `open`
}

/**
 * The rule between two groups.
 * @returns {HTMLElement} the rule
 */
function rule() {
  const el = document.createElement("div");                          // one line of `--line`
  el.className = "popup-rule";                                       // menu.css
  return el;                                                         // placed by `open`
}

/**
 * The box's place: its top-left corner at `at`, moved left and/or up to stay whole inside `within` (or the window
 * when it is none, or when the menu does not fit in it), `--s6` from its edges.
 * @param {{x: number, y: number}} at the corner wanted
 * @param {?DOMRect} within the box to stay inside, or null
 */
function place(at, within) {
  const gap = parseFloat(getComputedStyle(document.documentElement).getPropertyValue("--s6")) || 0;  // at the zoom
  const w = s.box.offsetWidth, h = s.box.offsetHeight;               // the menu as drawn
  const view = document.documentElement;                             // the window's own box
  const fits = within && within.width >= w + 2 * gap && within.height >= h + 2 * gap;  // room in the given box
  const room = fits ? within : { left: 0, top: 0, right: view.clientWidth, bottom: view.clientHeight };
  s.box.style.left = `${Math.max(room.left + gap, Math.min(at.x, room.right - gap - w))}px`;  // moved left if needed
  s.box.style.top = `${Math.max(room.top + gap, Math.min(at.y, room.bottom - gap - h))}px`;   // moved up if needed
}

/**
 * Light one entry (or none with -1), the others unlit.
 * @param {number} at its place, or -1
 */
function light(at) {
  s.lit = at;                                                        // where the keys are
  s.items.forEach((item, i) => item.el.classList.toggle("lit", i === at));  // one at most
}

/**
 * An entry chosen: the menu closes with the focus back where it was, then the entry runs (still inside the click's
 * or the key's handler). A staying entry runs with the menu left open, handed the rewrite of its own words.
 * @param {number} at its place
 */
function choose(at) {
  const item = s.items[at];                                          // read before the close empties the list
  if (item && item.stay) return void item.run((words) => relabel(item, words));  // open still; its words its own
  close(true);                                                       // the keys back where they were
  if (item) item.run();                                              // the act
}

/**
 * A staying entry's new words, while its menu is open (a call after the close does nothing).
 * @param {{el: HTMLElement}} item the entry as drawn
 * @param {string} words its words now
 */
function relabel(item, words) {
  if (s.open && s.items.includes(item)) item.el.textContent = words;  // this menu's entry, still drawn
}

/**
 * A key while the menu is open: a window chord closes it and goes on; every other key is held here: Esc closes,
 * ↓ ↑ light and stop at the ends, ↵ runs the lit entry, any other does nothing.
 * @param {KeyboardEvent} event the key
 */
function onKey(event) {
  if (!s.open) return;                                               // the page's keys as always
  const state = getState(), chord = chordOf(event);                  // the chords the window keeps; this key's name
  if (chord && state && state.window_keys.includes(chord)) return void close(true);  // closed; the key map acts
  event.preventDefault();                                            // nothing typed, nothing scrolled
  event.stopImmediatePropagation();                                  // no session, no panel, no key map
  const last = s.items.length - 1;                                   // the lowest entry
  if (event.key === "Escape") return void close(true);               // the focus back where it was
  if (event.key === "Enter") return void (s.lit >= 0 && choose(s.lit));  // the lit entry, inside the key's handler
  if (event.key === "ArrowDown") light(s.lit < 0 ? 0 : Math.min(s.lit + 1, last));  // down; the end stays
  if (event.key === "ArrowUp") light(s.lit < 0 ? last : Math.max(s.lit - 1, 0));    // up; the top stays
}

/**
 * Every press while the menu is open: one in the box is its own; one anywhere else closes it at its down and is
 * consumed whole (down, up, click), so that it does nothing else.
 * @param {Event} event a pointer or mouse event
 */
function onPointer(event) {
  if (event.type === "pointerdown") s.swallow = s.open && !s.box.contains(event.target);  // a press elsewhere
  if (!s.swallow) return;                                            // the menu's own, or none open
  if (event.type === "pointerdown") close(true);                     // gone at the press; a menu its right press
                                                                     // opens afterwards stays
  event.preventDefault();                                            // no default action
  event.stopImmediatePropagation();                                  // nobody else hears it
}

/**
 * Every push: a change of the zoom closes the menu (it was placed at the old one).
 * @param {object} state `model/state.State`
 */
function follow(state) {
  const zoom = state.settings ? state.settings.vars["--zoom"] : null; // the pushed factor
  if (s.zoom !== null && zoom !== s.zoom) close(true);               // placed at the old zoom
  s.zoom = zoom;                                                     // kept for the next push
}
