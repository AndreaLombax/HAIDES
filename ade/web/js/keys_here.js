// Where the keys go, read from the page's own state (`document.activeElement`, as the key menu reads it), never from
// `:focus-within`: a window behind another keeps its answer, as a multiplexer's active pane keeps its border. `where`
// answers `term` (the session's terminal, or the Shell tab's shell: the pane under the tabs has the keys), `shell` (the
// drawer's shell), `panel` (an open panel) or `list` (anywhere else: the list's keys work there, `js/keys`). `mount`
// writes the answer to the app's `data-keys` at each move of the focus and at each push, the attribute only when it
// changed, and beside it which element owns the keys' line when the focus is in one: a field with a line of its own
// (the new-session panel's two boxes, a rename), the Diff tab's head, or the session switcher's box (`js/switcher`,
// which takes the focus while open: its border is then the one line). That element carries `data-keys-line` and the
// app `data-keys-own`. The quiet look lights exactly one line in the accent from these (accent.css), and the key menu
// draws its menus from the same answer (`js/keymenu`). Nothing is sent, nothing is decided here.
import { subscribe } from "./store.js";                              // every pushed state

const OWN = ".other-box, .prompt-box, .rename-field, .diff-head, .switcher";  // the elements with a line of their own
let root = null;                                                     // `#app`, which carries the answer
let owner = null;                                                    // the element marked now, or null

/**
 * Where the keys go now.
 * @returns {string} `term`, `shell`, `panel` or `list`
 */
export function where() {
  const el = document.activeElement;                                 // where the keys go
  if (el && el.closest("#term, #shell-tab")) return "term";          // the widget's own field, or the tab's shell
  if (el && el.closest("#shell")) return "shell";                    // the drawer's shell
  return el && el.closest("#panel") ? "panel" : "list";              // an open panel, or the list's keys
}

/**
 * Write the answer on the app's root now, at each move of the focus and at each push.
 * @param {HTMLElement} el `#app`
 */
export function mount(el) {
  root = el;                                                         // the answer's place
  for (const kind of ["focusin", "focusout"]) document.addEventListener(kind, write);  // the focus moved
  subscribe(write);                                                  // a push may move it (a card takes the widget)
  write();                                                           // as the page starts
}

/**
 * The answer written, only when it changed (a write of the same value is still a change of the page), and the
 * element that owns the line marked, the one before unmarked.
 */
function write() {
  const now = where();                                               // where the keys go
  if (root.dataset.keys !== now) root.dataset.keys = now;            // the sheets follow it
  const el = document.activeElement;                                 // where the focus is
  const own = el instanceof Element ? el.closest(OWN) : null;        // a field's own line, the Diff head, or none
  if (own === owner) return;                                         // unchanged
  if (owner) owner.removeAttribute("data-keys-line");                // the line before goes back to rest
  owner = own;                                                       // the one now
  if (own) own.setAttribute("data-keys-line", "");                   // its line lit (accent.css)
  root.toggleAttribute("data-keys-own", Boolean(own));               // the region's line left at rest
}
