// The update line at the key menu's left (the place chosen on pictures): `0.1.1 is available • install`, then what
// the install answered. Page-local state, as
// `js/notify`'s is: nothing of it is sent to the backend, another page shows nothing of it. `js/main` mounts it on the
// menu's left cell (`.menu-left`, built and kept empty by `js/keymenu`, which does not import this module) and hands it
// each pushed state. It is the ONE page module that calls `shell_bridge.checkForUpdates` and `installUpdate`: only in
// the app's own window (`shell_bridge.has()`) and only while the person's setting `updates` is `on`. ONE check for a
// page's life, at the first pushed state that has both; a setting turned `on` later asks once at that push; a reload is
// a new page life, so a new check. Never on a timer.
// What it keeps is the last answer it received, for the page's life: `off` removes the line, `on` draws the kept one
// again with no call, and an install's answer that arrives while `off` is kept, not drawn. A failed CHECK is silent
// (the person did not ask for it); a failed INSTALL is said once on the message line, the line back as after the check.
// The progress comes on the listener given at the check (the install takes none) and is drawn, as a whole percent,
// only while an install this page started is pending. With the menu hidden by the setting `key_menu`, an answer that
// arrives (`available`, `installed`) is said once on the message line; the peeked menu shows the line whole. The line
// is rebuilt only when what it shows changes (`js/same`): nine to eleven pushes follow one click, and a control rebuilt
// under a pressed pointer loses the press. The version is drawn as text, never as markup. The page compares no version,
// reads no feed, builds no address, and never draws, links or opens the `url` of a `page` answer: the shell opens it.
import { say } from "./keymenu.js";                                  // the menu's message line
import { control, span } from "./look.js";                           // the small builders
import { changed } from "./same.js";                                 // what was drawn last
import { checkForUpdates, has, installUpdate } from "./shell_bridge.js";  // the host window's two calls
import { getState } from "./store.js";                               // the last pushed state, for an answer

const WORDS = {                                                      // what the line says, by what it shows
  available: (v) => `${v} is available`,                             // offered by the check
  asked: (v) => `${v} is available`,                                 // an install asked, no progress yet
  downloading: (v, percent) => `${v}: downloading ${percent} %`,     // from the first progress event
  installed: (v) => `${v} is installed: it runs from the next start`,  // put in place by this run
  page: (v) => `${v} is available: its page was opened in the browser`,  // the package installs nothing itself
};
const INSTALL = "install";                                           // the one control's word
const HINTS = {                                                      // the control's hint, where it is drawn
  available: "Install this version: it runs from the next start",    // offered
  page: "Open its page in the browser again",                        // what a second press does there
};
const s = { el: null, asked: false, pending: false, offered: null, shown: null };  // the module's page-local state

/**
 * Keep the menu's left cell for the line (`.menu-left`, which `js/keymenu` builds and keeps empty).
 * @param {HTMLElement} el the left cell
 */
export function mount(el) {
  s.el = el;                                                         // drawn into when what it shows changes
}

/**
 * Draw the pushed state: ask once when this page may, and draw the line again only when what it shows changed.
 * Nothing is decided here but when this page asks; every word comes from the shell's answers.
 * @param {object} state `model/state.State`
 */
export function render(state) {
  const on = allowed(state);                                         // the app's window, and the person allows it
  if (on && !s.asked) ask();                                         // one check for this page's life
  if (!changed("update_line", { on, shown: s.shown })) return;       // the same line as drawn: kept, not rebuilt
  s.el.replaceChildren(...(on && s.shown ? [line(s.shown)] : []));   // the line, or no node at all
}

/**
 * Whether this page may ask and draw: a host window, and the person's setting `updates` on.
 * @param {object} state `model/state.State`
 * @returns {boolean} allowed
 */
function allowed(state) {
  return has() && state.settings.values.updates === "on";            // both, read from the pushed state
}

/**
 * The page's one check: asked once, its progress listener given there (the install takes none).
 */
function ask() {
  s.asked = true;                                                    // never again on this page
  checkForUpdates(progress).then(checked);                           // the bridge answers, it never throws
}

/**
 * The check's answer: `available` offers its version, `installed` says it is in place; anything else is silent.
 * @param {{state: string, version: (string|undefined)}} answer as `shell_bridge.checkForUpdates` passes it on
 */
function checked(answer) {
  if (answer.state === "available") s.offered = answer.version;      // the version an install would put in place
  if (answer.state === "available" || answer.state === "installed") arrived({ kind: answer.state, version: answer.version });
}                                                                    // off, none, error, other: nothing drawn or said

/**
 * An answer to draw has arrived: kept, said once when the person's setting hides the menu, drawn.
 * @param {{kind: string, version: string}} shown what the line shows from now on
 */
function arrived(shown) {
  s.shown = shown;                                                   // kept for the page's life
  const state = getState();                                          // the last pushed state
  if (state && allowed(state) && state.settings.values.key_menu === "hidden") say(WORDS[shown.kind](shown.version));
  redraw();                                                          // drawn now, before any push
}

/**
 * A press on «install»: one install at a time; the words stay, the control goes until the answer.
 */
function press() {
  if (s.pending) return;                                             // one running: a second press does nothing
  s.pending = true;                                                  // until its answer
  s.shown = { kind: "asked", version: s.offered };                   // no control while it runs
  redraw();                                                          // at once
  installUpdate().then(answered);                                    // the shell installs, or opens the page
}

/**
 * The install's answer: `installed` stays; `page` keeps the control (it opens the page again); `error` is said once;
 * any answer draws the line as after the check otherwise.
 * @param {{state: string}} answer as `shell_bridge.installUpdate` passes it on
 */
function answered(answer) {
  s.pending = false;                                                 // a later progress event is not this install's
  if (answer.state === "installed") return arrived({ kind: "installed", version: answer.version });  // in place
  s.shown = { kind: answer.state === "page" ? "page" : "available", version: s.offered };  // else as after the check
  if (answer.state === "error") say(answer.error);                   // a failed install is said, once
  redraw();                                                          // drawn
}

/**
 * A progress event on the check's listener: drawn only while an install this page started is pending, as a whole
 * percent between 0 and 100; anything else is ignored.
 * @param {{percent: number}} event as the shell sends it
 */
function progress(event) {
  const percent = event ? event.percent : undefined;                 // what the shell passed on
  if (!s.pending || !Number.isFinite(percent)) return;               // not this page's install, or no number
  s.shown = { kind: "downloading", version: s.offered, percent: Math.min(100, Math.max(0, Math.floor(percent))) };
  redraw();                                                          // drawn
}

/**
 * Draw again from the last pushed state (an answer or an event arrived between two pushes).
 */
function redraw() {
  const state = getState();                                          // the last pushed state
  if (state) render(state);                                          // `changed` decides whether anything moves
}

/**
 * The line: its words (dim, clipped with an ellipsis, the whole words in its `title`), then, where it has one, the
 * menu's bullet and the one control, which are never cut.
 * @param {{kind: string, version: string, percent: (number|undefined)}} shown what it shows
 * @returns {HTMLElement} the line
 */
function line(shown) {
  const text = WORDS[shown.kind](shown.version, shown.percent);      // the version as the shell gave it, as text
  const el = document.createElement("div");                          // one row that never wraps
  el.className = "update-line";                                      // centre.css, the key menu's block
  el.title = text;                                                   // the whole words, when they are clipped
  el.append(span("update-words", text));                             // never markup
  const hint = HINTS[shown.kind];                                    // a control while offered, or after `page`
  if (hint) el.append(span("bullet", "•"), installControl(hint));    // the menu's bullet, the one control
  return el;                                                         // placed by `render`
}

/**
 * The one control, «install»: a press never takes the focus.
 * @param {string} hint its hint and accessible name
 * @returns {HTMLElement} the control
 */
function installControl(hint) {
  const el = control(INSTALL, hint, press);                          // the install, or the page again
  el.classList.add("update-install");                                // in the text's role (centre.css)
  el.addEventListener("mousedown", (event) => event.preventDefault());  // a press never takes the focus
  return el;                                                         // placed in the line
}
