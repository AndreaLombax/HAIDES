// The key menu in `#keymenu` (chosen on pictures):
// a cell at its left that this module keeps empty (its arrow went; the update line's), the keys of
// the moment centred, each key bright and its word dim (`look.keyWord`), a bullet between two — `n new session • ↵ open
// • f session alone • ? help`, with
// `e file alone` after `↵ open` while a file is open, `w waiting` before `? help` while a row needs you
// (`state.need_you`), and `r restart to update` before `? help` while the selected row's process runs an older Claude
// Code than the installed one (below) — and at its right end the shell control, then the `settings` button (the shell
// control drawn as `settings` is, its icon then its word, never lit; a press runs what the shell's
// chord runs, through `run`, and moves no focus itself; its hint names the chord, read from the key map at each
// draw), and last a small arrow in a control's 24 px box, as the list's chevron, that hides the menu or keeps it shown
// in one press: Lucide's `chevron-down` or `chevron-up`, centred in its box (a font's glyph sat at the font's own
// heights). It
// follows the person's setting `key_menu`, never the peek: pointing down while it is `shown` (a press sends `setting
// key_menu hidden`), up while it is `hidden` (the menu then seen only in the lower edge's peek; a press sends `setting
// key_menu shown`): the setting stays the one switch, never the view's wing `menu`, which a fold empties. Every entry
// and bullet takes the menu's own `dim`, each key the text colour; no bar. The other keys of the map (`d`, `tab`, `o`,
// `ctrl+q`, …) keep working by their keys and are listed by the help panel. One line above the keys says the last
// thing the page must tell the person (an answer that refused, a part not built yet, once each a settings file the
// start could not use); it takes no room while silent.
// Every entry is a control that runs what its key runs («No new key»): `js/main` hands
// this module the key map's one function (`keys.run`) at mount, so that no import cycle is made; a press on an entry
// never takes the focus. The menu follows the focus, the page's own state (`js/keys_here`): with the focus in the
// terminal it shows
// only what works there, `ctrl+q sessions` and `help` (no key drawn: `?` is the session's there), with
// `restart to update` between them (no key drawn) on the same terms as in the list; anywhere else the keys above; with the focus in the shell's drawer, `ctrl+q sessions`, the shell's chord to hide it, and
// `help`. It draws again from the store when the focus moves. While the list's edit mode is on (heard
// as `ade:edit`), the list's entries are the mode's only: `↵ rename • d hide • p pin • esc done`.
// `restart to update` is drawn only while the selected row's `behind` (the backend's words) is not empty, its `actions`
// hold `restart`, the edit mode is off and the agent view's row is not lit (no session is acted on then); with no chord
// for `restart` in the key map it is drawn with no key and works by a press. It runs `restart` through `run`, as `r`
// does (pressed twice: `js/keys` brings the keys to the list first when they are the session's and the list is shown);
// while a `restart` is pending for that row (`js/twice`, heard as `ade:twice`) its word reads `again to restart`.
// The menu hidden by the person's setting `key_menu` (`js/layout` writes `hidden`): a message is never
// lost. Each non-empty `say` puts `data-said` on the region for five seconds from that `say` (a new message starts the
// time again, an empty one ends it at once), wherever the window is; `centre.css` draws the message line alone, out of
// the flow, while the region is hidden, carries it, is not peeked and the window is not the session alone. It is the
// page's own state, as `js/twice`'s pending press is: nothing is sent, another page shows nothing of it. Shown or
// hidden, a message's words go at the end of its five seconds, and at once at the next key press (heard first, in the
// capture phase, before `js/keys` acts on that press: a message said by the same press comes after and keeps its time).
// A message said by `sayHeld` has no five seconds: it stays until the next key press, the next pointer press anywhere
// in the window (one listener of the window, in the capture phase: the press that led to it came before it), or the
// next `say` of anyone, an empty one too (a link shown in its folder: the file manager takes the focus, and a timed
// message would be gone at the return).
import { sendCommand } from "./api.js";                              // the arrow's one command: the setting
import { keyWord, control, icon, span } from "./look.js";            // the look's small builders
import { where } from "./keys_here.js";                              // where the keys go now
import { changed } from "./same.js";                                 // what was drawn last
import { getState } from "./store.js";                               // the last pushed state, for a focus that moved
import { pressed } from "./twice.js";                                // a pending first press: the entry's words
import { lit as viewLit } from "./view_row.js";                      // the agent view's row lit: no session acted on

const ENTRIES = ["page:new", "page:type", "centre", "fold", "page:waiting", "restart", "page:help"];  // the list's
const RESTART = "restart";                                           // the entry drawn only for an older program
const UPDATE = { word: "restart to update", again: "again to restart" };  // its word; while a press is pending
const WORDS = {                                                      // a value of the key map → its word in the menu
  "page:new": "new session", "page:type": "open",
  centre: "file alone",                                              // only while a file is open
  fold: "session alone", "page:waiting": "waiting",                  // `w` only while a row needs you
  unfold: "sessions", "page:help": "help",                           // the terminal's two, and help
  shell: "hide shell",                                               // the shell's drawer, from inside it
};
const HINTS = {                                                      // a control's hint: what it does
  "page:new": "A new session", "page:type": "Type in the session, or open it",
  centre: "Show the open file alone, or the session beside it",
  fold: "The session alone, or back to what it hid", unfold: "Bring the list back",
  "page:help": "Help: every key and what it does",                   // also its name (`look.control`)
  "page:waiting": "Go to the next session that needs you, the longest wait first",
  shell: "Hide the shell, the keys back to the session",             // from inside the drawer
};
const KEYS = { up: "↑", down: "↓", enter: "↵", tab: "tab", esc: "esc" };  // how a chord's key is drawn
const MODE = [["page:type", "rename", "Rename the selected session in place"],  // the edit mode's entries
  ["hide", "hide", "Hide the selected session (pressed twice)"], ["pin", "pin", "Pin or unpin the selected session"],
  ["page:back", "done", "Leave the edit mode"]];
const SHELL_HINT = "Show or hide the shell";                        // the shell control's hint; its chord added
const ARROW = {                                                      // the setting `key_menu` → the arrow's face
  shown: { face: "down", icon: "chevron-down", hint: "Hide the key menu", sends: "hidden" },  // a press hides it
  hidden: { face: "up", icon: "chevron-up", hint: "Keep the key menu shown", sends: "shown" },  // seen in the peek
};
const SAID_MS = 5000;                                                // a message's five seconds as the line alone
const SAID = "data-said";                                            // the region's attribute for that time (centre.css)
let editing = false;                                                 // the list's edit mode is on (`ade:edit`)
let items = null;                                                    // the centred keys
let said = null;                                                     // the last message
let region = null;                                                   // `#keymenu`, which carries `data-said`
let saidTimer = null;                                                // the running five seconds, or null
let held = false;                                                    // the line's message waits for a press (`sayHeld`)
let act = () => {};                                                  // runs a value of the key map, as its key does
let shell = null;                                                    // the shell control, before «settings»
let arrow = null;                                                    // the arrow after «settings»
let menuValue = "shown";                                             // the setting `key_menu` as last drawn
const told = new Set();                                              // the settings' problems said on this page

/**
 * Build this module's part of the page inside its region, once.
 * @param {HTMLElement} el the region of index.html named in this file's first line
 * @param {function(string): void} [run] runs a value of the key map exactly as its key does (`keys.run`)
 */
export function mount(el, run = act) {
  act = run;                                                         // the key map's one path
  region = el;                                                       // for the message's five seconds
  said = document.createElement("div");                              // the message line
  said.className = "said";                                           // above the keys, only when it says something
  const left = document.createElement("div");                        // the left end, kept empty: the keys stay
  left.className = "menu-left";                                      // centred in the menu's three columns
  items = document.createElement("div");                             // the keys
  items.className = "menu-keys";                                     // centred
  const right = document.createElement("div");                       // the right end
  right.className = "menu-right";                                    // the shell control, the settings button
  shell = control(face("square-terminal", "shell"), SHELL_HINT, () => act("shell"));  // what the shell's chord runs
  shell.classList.add("menu-shell");                                 // before «settings», in the menu's one tone
  shell.addEventListener("mousedown", (event) => event.preventDefault());  // a press never takes the focus
  const settings = control(face("sliders-horizontal", "settings"), "Settings", () => document.dispatchEvent(new CustomEvent(
    "ade:panel", { detail: "settings" })));                          // the settings panel, routed by `js/main`
  settings.classList.add("menu-settings");                           // before the arrow
  arrow = control(icon(ARROW.shown.icon), ARROW.shown.hint, pressArrow);  // the setting, flipped
  arrow.dataset.face = ARROW.shown.face;                             // the chevron drawn in it
  arrow.classList.add("menu-arrow");                                 // at the right end
  arrow.addEventListener("mousedown", (event) => event.preventDefault());  // a press never takes the focus
  right.append(shell, settings, arrow);                              // placed
  el.append(said, left, items, right);                               // in the region
  window.addEventListener("keydown", cleared, true);                 // the capture phase: before `js/keys`
  window.addEventListener("pointerdown", released, true);            // a pointer press: a held message goes
  for (const kind of ["focusin", "focusout"]) {                      // the focus moved: the menu follows it
    document.addEventListener(kind, () => { if (getState()) render(getState()); });  // from the last push
  }
  document.addEventListener("ade:edit", (event) => { editing = event.detail; if (getState()) render(getState()); });
  document.addEventListener("ade:twice", () => { if (getState()) render(getState()); });  // the entry's pending word
}

/**
 * Draw the pushed state (at every push, and when the focus moves). Nothing is decided here.
 * @param {object} state `model/state.State`
 */
export function render(state) {
  sayProblems(state);                                                // a settings file the start could not use
  drawArrow(state.settings.values.key_menu);                         // before the keys' own early return
  const waiting = state.need_you > 0;                                // someone needs you: `w` applies
  const terminal = where();                                          // where the keys go now (js/keys_here)
  const update = updateEntry(state);                                 // `restart to update`'s word and hint, or null
  if (!changed("keymenu", { keys: state.keys, file: state.view.file !== null, waiting, terminal, editing, update })) {
    return;                                                          // the same keys as drawn
  }
  const entries = terminal === "term" ? terminalEntries(state.keys, update)  // the session's
    : terminal === "shell" ? shellEntries(state.keys) : listEntries(state, waiting, update);  // the shell's; the list's
  items.replaceChildren(...entries);                                 // whole
  const chord = chordWord(state.keys, "shell");                      // the chord that does what the control does
  const hint = chord ? `${SHELL_HINT}, as ${chord} does` : SHELL_HINT;  // with none mapped, the words alone
  shell.title = hint;                                                // its hint
  shell.setAttribute("aria-label", hint);                            // and its name
}

/**
 * The arrow's chevron and hint for the setting `key_menu` as pushed (an unknown value reads as `shown`); the DOM is
 * written only when it changed.
 * @param {string} value `shown` or `hidden`
 */
function drawArrow(value) {
  menuValue = value === "hidden" ? "hidden" : "shown";               // the two values of the setting
  const { face, hint } = ARROW[menuValue];                           // its face, its words
  if (arrow.dataset.face === face) return;                           // drawn already
  arrow.dataset.face = face;                                         // the chevron drawn from now on
  arrow.replaceChildren(icon(ARROW[menuValue].icon));                // pointing down or up
  arrow.title = hint;                                                // its hint
  arrow.setAttribute("aria-label", hint);                            // and its name
}

/**
 * A press on the arrow: the setting `key_menu` flipped, as the settings panel's row sends it; a refusal is said.
 */
function pressArrow() {
  sendCommand("setting", { name: "key_menu", value: ARROW[menuValue].sends })  // the person's setting
    .then((answer) => { if (!answer.ok) say(refused("setting", answer.error)); });  // a refusal, in words
}

/**
 * An icon and its word side by side, as a control of the right end shows them.
 * @param {string} name a key of `look.ICONS` (Lucide's name)
 * @param {string} word the word after it
 * @returns {HTMLElement} the face of the control
 */
function face(name, word) {
  const el = document.createElement("span");                         // its icon and its word
  el.className = "with-icon";                                        // side by side (gap 6)
  el.append(icon(name), word);                                       // the icon, then the word
  return el;                                                         // given to `look.control`
}

/**
 * The entries with the focus in the shell's drawer: the reserved chord's, the shell's own chord, help with no key.
 * @param {object} keys `state.keys`
 * @returns {HTMLElement[]} the menu, left to right
 */
function shellEntries(keys) {
  return bulleted([entry("unfold", drawn(chordFor(keys, "unfold")), WORDS.unfold),  // `ctrl+q sessions`
    entry("shell", drawn(chordFor(keys, "shell")), WORDS.shell),     // `ctrl+` hide shell`
    entry("page:help", "", WORDS["page:help"])]);                    // `help`
}

/**
 * The entries with the focus in the terminal: the reserved chord's, `restart to update` with no key while it applies,
 * and help with no key (`?` and `r` are the session's).
 * @param {object} keys `state.keys`
 * @param {?{word: string, hint: string}} update the entry's word and hint, or null
 * @returns {HTMLElement[]} the menu, left to right
 */
function terminalEntries(keys, update) {
  const restart = update ? [entry(RESTART, "", update.word, update.hint)] : [];  // `restart to update`, no key
  return bulleted([entry("unfold", drawn(chordFor(keys, "unfold")), WORDS.unfold),  // `ctrl+q sessions`
    ...restart, entry("page:help", "", WORDS["page:help"])]);        // `help`
}

/**
 * The words and hint of `restart to update` for the selected row, or null when it is not drawn: its `behind` empty,
 * no `restart` among its `actions`, the edit mode on, or the agent view's row lit. While a `restart` is pending for that
 * row its word reads `again to restart`.
 * @param {object} state `model/state.State`
 * @returns {?{word: string, hint: string}} what the entry reads, or null
 */
function updateEntry(state) {
  const row = state.rows.find((r) => r.key === state.view.selected);  // the selected row, as pushed
  if (!row || !row.behind || !row.actions.includes(RESTART) || editing || viewLit(state)) return null;  // not drawn
  const held = pressed();                                            // a first press, if any
  const again = Boolean(held) && held.value === RESTART && held.row === row.key;  // pending for this row
  return { word: again ? UPDATE.again : UPDATE.word,                 // its word now
    hint: `This session ${row.behind}. Restart it to update (pressed twice).` };  // the backend's words in it
}

/**
 * The entries anywhere else: the keys of the moment that are mapped and apply, in `ENTRIES`' order;
 * `restart to update` while it applies, with its key when the map has one and with none otherwise.
 * @param {object} state `model/state.State`
 * @param {boolean} waiting someone needs you
 * @param {?{word: string, hint: string}} update the entry's word and hint, or null
 * @returns {HTMLElement[]} the menu, left to right
 */
function listEntries(state, waiting, update) {
  if (editing) return bulleted(MODE.filter(([v]) => chordFor(state.keys, v))  // the edit mode's own
    .map(([v, word, hint]) => entry(v, drawn(chordFor(state.keys, v)), word, hint)));
  const shown = ENTRIES.filter((v) => (v === RESTART ? Boolean(update) : chordFor(state.keys, v))  // mapped; or
    && (v !== "centre" || state.view.file !== null)                  // `file alone` beside a file
    && (v !== "page:waiting" || waiting));                           // `w` while someone needs you
  return bulleted(shown.map((v) => (v === RESTART ? entry(v, chordWord(state.keys, v), update.word, update.hint)  // `r`
    : entry(v, drawn(chordFor(state.keys, v)), WORDS[v]))));         // `n new session`
}

/**
 * The entries with a bullet between two, in the menu's one tone.
 * @param {HTMLElement[]} entries left to right
 * @returns {HTMLElement[]} the menu, left to right
 */
function bulleted(entries) {
  return entries.flatMap((el, i) => (i ? [span("bullet", "•"), el] : [el]));  // `•` before all but the first
}

/**
 * One entry: a control that runs `value` as its key does, its press kept from the focus; its key bright, its word dim.
 * @param {string} value a value of the key map
 * @param {string} key the chord as drawn, or "" (help in the terminal: the word alone)
 * @param {string} word what it does
 * @param {string} [hint] its hint, else the value's own
 * @returns {HTMLElement} the entry
 */
function entry(value, key, word, hint = HINTS[value]) {
  const text = key ? `${key} ${word}` : word;                        // what it reads
  const el = control(key ? keyWord(key, word) : word, hint || text, () => act(value));  // what its key does
  el.classList.add("key");                                           // a key of the menu
  el.addEventListener("mousedown", (event) => event.preventDefault());  // a press never takes the focus
  return el;                                                         // placed by `render`
}

/**
 * Say once, in the message line, each problem of a settings file the start could not use.
 * @param {object} state `model/state.State`
 */
function sayProblems(state) {
  const fresh = state.settings.problems.filter((p) => !told.has(p.message));  // not said yet on this page
  fresh.forEach((p) => told.add(p.message));                         // once each
  if (fresh.length) say(fresh.map((p) => p.message).join(" · "));    // after the start, in the message line
}

/**
 * Show one message on the line above the keys for five seconds from now, or until the next key press; while the menu
 * is hidden by the setting it is drawn alone for that time (`data-said` on the region, drawn by `centre.css`).
 * @param {string} text what the person should read
 */
export function say(text) {
  if (!said) return;                                                 // not mounted yet: nothing to write in
  held = false;                                                      // a held message ends with any `say`
  said.textContent = text;                                           // replaced whole
  clearTimeout(saidTimer);                                           // a new message starts the time again
  saidTimer = text ? setTimeout(unsaid, SAID_MS) : null;             // five seconds from the `say`; none for silence
  region.toggleAttribute(SAID, !!text);                              // on for a message, off at once for silence
}

/**
 * Show one message on the line above the keys with no time: it stays until the next key press, the next pointer press
 * in the window, or the next `say` (an empty one too); while the menu is hidden it is drawn alone as long.
 * @param {string} text what the person should read
 */
export function sayHeld(text) {
  say(text);                                                         // written as any message, `data-said` with it
  clearTimeout(saidTimer);                                           // no five seconds for this one
  saidTimer = null;                                                  // none runs
  held = Boolean(text) && Boolean(said);                             // a press ends it; silence holds nothing
}

/**
 * A pointer press anywhere in the window, heard before the page acts on it: a held message goes at once; a timed one
 * keeps its time.
 */
function released() {
  if (held) say("");                                                 // silence ends it
}

/**
 * The five seconds of the last message are over: its words go, from the menu's line and from the line alone.
 */
function unsaid() {
  saidTimer = null;                                                  // spent
  region.removeAttribute(SAID);                                      // centre.css draws nothing of it now
  said.textContent = "";                                             // the words go, the menu shown or hidden
}

/**
 * A key press, heard before the page acts on it: a message standing goes at once.
 */
function cleared() {
  if (said && said.textContent) say("");                             // silence ends the time too
}

/**
 * A refused answer's words with the command named once: the error as it is when it already begins with the
 * command's own name and a colon (the table names it when an argument is refused: `size: must be…`), else the
 * page's word for what was asked before it (`open: a.py: no such file…`). The table's answers do not change.
 * @param {string} word the page's word for what was asked (`widths`, `open`)
 * @param {string} error the answer's `error`
 * @param {string} [name] the command's name, when it is not `word` (`open-file` for `open`)
 * @returns {string} what the person reads
 */
export function refused(word, error, name = word) {
  return String(error).startsWith(`${name}:`) ? String(error) : `${word}: ${error}`;  // the name said once
}

/**
 * The chord the menu draws for a value of the key map (`r`, `ctrl+q`, `↵`), or "" when the map has none.
 * @param {object} keys `state.keys`: chord → value
 * @param {string} value a command's name or `page:<action>`
 * @returns {string} for the eye
 */
export function chordWord(keys, value) {
  const chord = chordFor(keys, value);                               // the first chord that runs it
  return chord ? drawn(chord) : "";                                  // drawn, or nothing
}

/**
 * The first chord of the key map that runs `value` (`n` before `+`), or undefined.
 * @param {object} keys `state.keys`: chord → value
 * @param {string} value a command's name or `page:<action>`
 * @returns {string|undefined} the chord
 */
function chordFor(keys, value) {
  return Object.keys(keys).find((chord) => keys[chord] === value);   // in the map's order
}

/**
 * A chord as the menu draws it: `ctrl+q`, `↵`, `?`.
 * @param {string} chord the key map's name
 * @returns {string} for the eye
 */
function drawn(chord) {
  const parts = chord.split("+");                                    // modifiers, then the key
  const key = parts.pop() || "+";                                    // `+` itself splits into empty parts
  return [...parts.filter((p) => p), KEYS[key] || key].join("+");    // e.g. `ctrl+q`
}
