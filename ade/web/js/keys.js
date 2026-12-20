// Key map → commands: with the focus in the bar, a chord of `state.keys` either runs a `page:` action
// of this page or sends its command. The names come from the key map the backend has checked, which is why this
// module alone may pass `sendCommand` a name that is not a literal (guard).
// A chord's name is written as the key map writes it: `ctrl+`, `alt+`, `shift+` in that order, then a named key
// (`up`, `down`, `enter`, `tab`, `esc`) or the character typed (Shift is part of a character, never a modifier).
// The chords of `state.window_keys` act wherever the focus is: one listener in the capture phase takes
// them before a panel, either terminal's widget or the key map, so each runs once and reaches no session and no shell
// (zoom; the shell's drawer, through `js/shell`'s `toggle`, which moves the focus after the answer); it
// also takes the reserved chord pressed inside a panel or the shell's drawer (the panel's own
// listener stopped it there; the drawer's widget has no handler of its own). The shell's drawer keeps its keys from
// the key map as the terminal does. A chord's name: Shift is named beside Ctrl or Alt and a letter (`ctrl+shift+s` is
// not `ctrl+s`), and the dead backquote of a `us+intl` layout (`key` `Dead`, `code` `Backquote`) reads as `` ` ``.
// A key map's value that asks to look at something else closes the open panel first (`js/panels`); Esc outside
// the terminal and outside a panel is `page:back`: it closes a panel, or asks the backend's `unfold`.
// A click on a row does what ↵ does: the key map holds every key until the answer (the
// letters typed meanwhile are meant for the session), then the focus goes to the terminal once the state shows a pty
// of that row, else it stays in the list. Arrows and Ctrl+Q leave the focus in the list.
// `run` is the one path from a value of the key map to what it does: a key calls it,
// and so does a click on the key menu's entry (`js/main` hands it to `js/keymenu`: no import cycle). The reserved
// command puts the focus in the list, as its chord does from the terminal. A mode of the list (the edit mode,
// the filter's line) is asked first whether it holds the value, through the functions `js/main` hands `useModes`
// (this module imports neither); Esc goes back in this order: a pending second press, the filter's line, an open
// panel, the edit mode, then `unfold` (a rename field and the filter's field take their own Esc first).
// Restart is pressed twice, and so are hide (`d`: «d always hides») and a
// chord a kept key map binds to Claude Code's delete (the page asks no dialog of the browser): a first
// press, by key or by a click, only arms `js/twice` (the list says it); the second within five seconds sends it once.
// Any other key only cancels it and does nothing else (a modifier alone is no key; the window's chords act as anywhere
// and leave it alone); Esc cancels it and nothing else. A selection that moved, or a focus that left the list, cancels
// it too. `restart` run while the keys are the session's (the key menu's `restart to update`, pressed from the
// terminal; where the keys go is read at the press): with the list shown the keys go to the list FIRST, then the press
// arms (armed first, the focus leaving the terminal would cancel it); with the list not shown it arms in place and no
// focus moves, and a second press of the entry sends it.
// The agent view's row (`js/view_row`) is the place above the first session row: ↑ there opens it as a press does,
// the keys staying in the list. While it is lit, ↓ selects the first session row (sent even when that row is the
// hidden selection), ↑ does nothing, ↵ gives the keys to the pane (in the edit mode too: nothing is renamed), and a
// command that acts on the selected session sends nothing (`s`, `r`, `d`). With no place every key is as before.
// While the list is not shown (`js/layout`'s `listShown`: the session alone, a start with no wing, a window too narrow
// for the bar) ↑ and ↓ open the session switcher (`js/switcher`) instead of selecting unseen; `page:switch`, a chord
// of `state.window_keys`, opens it wherever the focus is. Neither opens it while an open is unanswered.
import { sendCommand } from "./api.js";                              // the one way out
import { refused, say } from "./keymenu.js";                         // an answer the person should read, named once
import * as panelNew from "./panel_new.js";                          // the new-session panel
import * as panels from "./panels.js";                              // the panels' rule: what closes the open one
import { holds as panelHolds } from "./panel_tab.js";               // an open panel holds `tab`
import { toggle as toggleShell } from "./shell.js";                  // the shell's drawer, its focus
import { pointed } from "./pointed.js";                              // the highlighted file (`o`)
import * as twice from "./twice.js";                                 // a key pressed twice
import * as viewRow from "./view_row.js";                             // the agent view's row, above the first
import { listShown } from "./layout.js";                             // the list drawn now, or not
import { where } from "./keys_here.js";                              // where the keys go, read at a press
import * as switcher from "./switcher.js";                           // the box to choose a session

const NAMED = { ArrowUp: "up", ArrowDown: "down", Enter: "enter", Tab: "tab", Escape: "esc" };  // keys by a word
let current = null;                                                  // the last pushed state
let takesSession = new Set();                                        // commands with a `session` argument
let opening = false;                                                 // ↵ or a click asked for an open not answered
const FOCUS_WAIT_MS = 5000;                                          // after the answer: a pty of the row, its loader 3 s at most
const wanted = { key: null, until: 0 };                              // the row whose pty takes the focus when shown
const TWICE = new Set(["restart", "hide", "delete"]);                // the values a person presses twice
const MODIFIERS = new Set(["Shift", "Control", "Alt", "Meta", "AltGraph", "CapsLock", "NumLock", "OS"]);  // no key
let modes = { takes: () => false, closeLine: () => false, leaveMode: () => false, edit() {}, filter() {} };  // C

/**
 * Take the list's modes, handed by `js/main`: `takes(value)` (a mode holds it: nothing else runs),
 * `closeLine()` and `leaveMode()` (Esc's steps, each true when it closed something), `edit()` and `filter()` (`m`, `/`).
 * @param {object} given the functions of `js/edit` and `js/filter`
 */
export function useModes(given) {
  modes = { ...modes, ...given };                                    // the ones given replace the defaults
}

/**
 * The key map's name for a key event, or null for a key the map cannot name (a modifier alone, F-keys…).
 * @param {KeyboardEvent} event the key pressed
 * @returns {string|null} e.g. `ctrl+q`, `up`, `shift+tab`, `+`
 */
export function chordOf(event) {
  const named = NAMED[event.key];                                    // a key named by a word
  const typed = event.key === "Dead" && event.code === "Backquote" ? "`" : event.key;  // us+intl's dead backquote
  const key = named || (typed.length === 1 ? typed.toLowerCase() : null);  // or one character
  if (!key || key === " ") return null;                              // nothing the map can name
  const mods = [];                                                   // in the key map's order
  if (event.ctrlKey) mods.push("ctrl");                              // ctrl first
  if (event.altKey) mods.push("alt");                                // then alt
  if (event.shiftKey && (named || ((event.ctrlKey || event.altKey) && /^[a-z]$/.test(key)))) mods.push("shift");  // a
                                                                     // named key, or a held letter
  return [...mods, key].join("+");                                   // e.g. `ctrl+q`
}

/**
 * Listen for keys on the document, once.
 */
export function mount() {
  document.addEventListener("keydown", onWindowKey, true);          // capture: before a panel and the widget
  document.addEventListener("keydown", onKey);                       // bubbling: the terminal and panels act first
  for (const kind of ["focusin", "focusout"]) document.addEventListener(kind, leftList);  // a pending press's end
  sendCommand("commands").then((answer) => {                         // the table, to know who takes a session
    if (!answer.ok) return;                                          // a failed read: nothing is guessed
    takesSession = new Set(answer.result.filter((c) => c.args.some((a) => a.type === "session")).map((c) => c.name));
  });
}

/**
 * Draw the pushed state; called at every push. Nothing is decided here.
 * @param {object} state `model/state.State`
 */
export function render(state) {
  current = state;                                                   // the keys and the selection, as pushed
  const held = twice.pressed();                                      // a first press waiting for its second
  if (held && held.row !== state.view.selected) twice.cancel();      // the selection moved: cancelled
  takeFocus();                                                       // a pty of the row asked for may show now
}

/**
 * A click on a row: what ↵ does for it. `select … now` is sent (the backend opens a
 * background row from a fresh read, waking one that is not running; an interactive row gets its card); the key map
 * holds every key until the answer, then the focus goes to the terminal once the state shows a pty of that row.
 * @param {string} key the row clicked
 */
export function openRow(key) {
  wanted.key = null;                                                 // a new click replaces an older one
  opening = true;                                                    // the key map waits for the answer
  panels.select({ session: key, now: true }).then((answer) => {     // a panel closed first
    opening = false;                                                 // answered
    if (answer.ok) focusWhenLive(key); else say(refused("select", answer.error));  // the keys, or why not
  });
}

/**
 * A chord of `state.window_keys`, wherever the focus is: its default prevented (the browser's own zoom), the key
 * stopped (no panel, no widget, no `onKey`: nothing reaches the session or the shell) and its command sent once:
 * `shell` through `js/shell` (the focus after the answer), a page action through `run` (the switch), any other as it
 * is. The reserved chord keeps its two paths (the terminal's handler, `onKey`), and is taken here inside a panel or
 * the shell's drawer.
 * @param {KeyboardEvent} event the key
 */
function onWindowKey(event) {
  if (!current) return;                                              // nothing pushed yet
  const chord = chordOf(event);                                      // the key map's name for it
  const value = chord && current.window_keys.includes(chord) ? current.keys[chord] : undefined;  // kept from the session
  if (value === "unfold" && inPanel(event)) return leavePanel(event); // the reserved chord inside a panel or the shell
  if (!value || value === "unfold") return;                          // not a window chord, or the reserved one's paths
  event.preventDefault();                                            // not the browser's zoom
  event.stopPropagation();                                           // reaches no panel, no widget, no `onKey`
  if (value === "shell") return toggleShell();                       // the drawer: the focus moves after the answer
  if (value.startsWith("page:")) return run(value);                  // the page's own (the switch), never sent
  sendCommand(value).then((answer) => { if (!answer.ok) say(refused(value, answer.error)); });  // once
}

/**
 * True when a key was pressed inside the panel's region (`#panel`) or the shell's drawer (`#shell`).
 * @param {KeyboardEvent} event the key
 * @returns {boolean} inside a panel or the drawer
 */
function inPanel(event) {
  return event.target instanceof Element && !!event.target.closest("#panel, #shell, #shell-tab");  // a field, a shell
}

/**
 * The reserved chord pressed inside a panel: kept from the panel, which closes, then `unfold` once, and the focus
 * in the list, as the chord does from the terminal. Elsewhere the terminal and `onKey` act on it already.
 * @param {KeyboardEvent} event the key
 */
function leavePanel(event) {
  event.preventDefault();                                            // nothing typed into the field
  event.stopPropagation();                                           // the panel's listener and `onKey` never see it
  panels.unfold().then((answer) => { if (!answer.ok) say(refused("unfold", answer.error)); });  // closed, then sent
  document.dispatchEvent(new CustomEvent("ade:focus", { detail: "list" }));  // the manager's list
}

/**
 * A key pressed outside the terminal and outside a panel: run what the key map says.
 * @param {KeyboardEvent} event the key
 */
function onKey(event) {
  if (!current || event.defaultPrevented) return;                    // nothing drawn yet, or taken already
  const target = event.target instanceof Element ? event.target : null;  // where the key was pressed
  if (target && target.closest("#term, #panel, #shell, #shell-tab")) return;  // the terminal, a panel, a shell keep theirs
  if (opening) { event.preventDefault(); return; }                   // keys meant for the session: never commands
  const chord = chordOf(event);                                      // the key map's name for it
  const value = chord ? current.keys[chord] : undefined;             // a command or a page action
  if (onlyCancels(event, chord, value)) { event.preventDefault(); return; }  // a pending press: cancelled, nothing else
  if (!value) return;                                                // not in the map: left to the browser
  wanted.key = null;                                                 // the person acts in the list: the focus stays
  event.preventDefault();                                            // the map's, not the browser's
  run(value);                                                        // done
}

/**
 * Run one value of the key map exactly as its key does: a page action, or a command with the selected session when it
 * takes one (a key and the key menu's entry both come here).
 * @param {string} value a command's name or `page:<action>`
 */
export function run(value) {
  if (value === "shell") return toggleShell();                       // the drawer: the focus after the answer
  const viewLit = viewRow.lit(current);                              // the agent view's row lit: no session's
  if (!(viewLit && value === "page:type") && modes.takes(value)) return;  // a mode of the list holds it (never ↵
                                                                     // on the view's row: nothing to rename)
  if (panelHolds(value)) return;                                     // `tab` while a panel is open: nothing
  if (value.startsWith("page:")) return pageAction(value.slice(5));  // stays in this page
  if (viewLit && takesSession.has(value)) return;                    // the hidden selection is not acted on
  const selected = current.view.selected;                            // the row the key acts on
  if (takesSession.has(value) && !selected) return say(`${value}: no session is selected`);  // said, not sent
  if (value === "restart" && where() === "term" && listShown()) focusList();  // the session's keys: to the list first
  if (TWICE.has(value) && !secondPress(value, selected)) return;     // a first press: nothing sent, the list says it
  const args = takesSession.has(value) ? { session: selected } : {}; // the session when the command takes one
  if (panels.LEAVING.has(value)) panels.closeOpen();                // it asks to look at something else
  sendCommand(value, args).then((answer) => { if (!answer.ok) say(refused(value, answer.error)); });  // its answer
  if (value === "unfold") focusList();                               // the reserved command: the list takes the keys
}

/**
 * With a first press pending, a key other than its second only cancels it: the map's or not, Esc
 * included. A modifier alone is no key; the window's chords (`state.window_keys`) act as anywhere and leave it alone.
 * @param {KeyboardEvent} event the key
 * @param {string|null} chord its name in the key map
 * @param {string|undefined} value what the map runs for it
 * @returns {boolean} true: the key cancelled the pending press and does nothing else
 */
function onlyCancels(event, chord, value) {
  const held = twice.pressed();                                      // a first press waiting for its second
  if (!held || MODIFIERS.has(event.key)) return false;               // nothing pending, or no key at all
  if (chord && current.window_keys.includes(chord)) return false;    // zoom, the reserved chord: as anywhere
  if (value === held.value) return false;                            // its second press: `run` sends it
  twice.cancel();                                                    // any other key only cancels
  return true;                                                       // and does nothing else
}

/**
 * The press of a value pressed twice on `row`: the second one when its first is pending for the same row (it is
 * spent, and the command goes), else a first press, which only arms `js/twice`.
 * @param {string} value `restart`, `hide`, `delete`
 * @param {string} row the selected row's key
 * @returns {boolean} true: send it now
 */
function secondPress(value, row) {
  const held = twice.pressed();                                      // a first press, if any
  if (held && held.value === value && held.row === row) {            // its second, within five seconds
    twice.cancel();                                                  // spent
    return true;                                                     // sent once
  }
  twice.arm(value, row);                                             // a first press: nothing sent
  return false;                                                      // the list says what to press
}

/**
 * A focus that moved out of the list cancels a pending press: read from `document.activeElement`.
 */
function leftList() {
  const el = document.activeElement;                                 // where the keys go now
  if (twice.pressed() && !(el && el.closest("#sessions"))) twice.cancel();  // left the list
}

/**
 * Ask the page to put the focus in the list (`js/main` routes it), as the reserved chord does from the terminal.
 */
function focusList() {
  document.dispatchEvent(new CustomEvent("ade:focus", { detail: "list" }));  // the manager's list
}

/**
 * The actions of the key map that stay local to the page.
 * @param {string} action `up`, `down`, `type`, `open`, `new`, `settings`, `help`, `history`, `back`, `waiting`,
 *   `switch`
 */
function pageAction(action) {
  if (action === "back") return back();                              // Esc outside the terminal and the panels
  if (action === "edit") return modes.edit();                        // the list's edit mode
  if (action === "filter") return modes.filter();                    // the filter's line
  if (action === "waiting") return nextWaiting();                    // the next session that needs you
  if (action === "switch") return void (opening || switcher.open(1));  // the box, unless an open is unanswered
  if ((action === "up" || action === "down") && !listShown()             // the list not shown: the box (refused in
    && (opening || switcher.open(action === "up" ? -1 : 1))) return;   // the edit mode, or with no entry: as before)
  if (action === "up" || action === "down") return move(action === "up" ? -1 : 1);  // the selection moves
  if (action === "type") return typeOrOpen();                        // into the session, or open it
  if (action === "new") return panelNew.open(document.getElementById("panel"));  // the new-session panel
  if (action === "settings" || action === "help" || action === "history") return panel(action);  // the other
                                                                     // panels (settings, help, the history)
  if (action === "open") return openPointed();                       // the highlighted file
  say(`${action}: not an action of this page`);                      // a key map the backend let through
}

/**
 * `w`: the backend selects the next session that needs you, the longest wait first, as an arrow does;
 * the focus stays where it is.
 */
function nextWaiting() {
  panels.nextWaiting().then((answer) => { if (!answer.ok) say(refused("next-waiting", answer.error)); });  // said
}

/**
 * `o`: open the highlighted file (the line the pointer rests on in Files or the Diff tab), or say there is none.
 */
function openPointed() {
  const path = pointed();                                            // its path in the checkout, or null
  if (!path) return say("open: no file is highlighted: rest the pointer on one in Files or the Diff tab");
  panels.openFile({ path }).then((answer) => {                     // the pane shows it
    if (!answer.ok) say(refused("open", answer.error, "open-file"));  // refused: said, the name once
  });
}

/**
 * Ask the page to open a panel over the centre (`js/main` routes it, closing the one open).
 * @param {string} name `settings`, `help` or `history`
 */
function panel(name) {
  document.dispatchEvent(new CustomEvent("ade:panel", { detail: name }));  // routed by `js/main`
}

/**
 * Select the row above or below the selected one (at once: the attach waits for the rest). The agent view's row is
 * above the first session row: ↑ there opens it as a press does, the keys staying here; while it is lit ↓ selects
 * the first session row (sent even when it is the hidden selection) and ↑ does nothing.
 * @param {number} delta -1 up, +1 down
 */
function move(delta) {
  const rows = current.rows;                                         // in the list's order
  if (viewRow.lit(current)) return delta > 0 && rows.length ? panels.select({ session: rows[0].key }) : undefined;
  if (!rows.length) return;                                          // nothing to move over
  const at = rows.findIndex((r) => r.key === current.view.selected); // where the selection is
  if (at === 0 && delta < 0 && viewRow.shown(current)) return viewRow.press({ focus: false });  // the view's row
  const next = at < 0 ? (delta > 0 ? 0 : rows.length - 1) : Math.max(0, Math.min(rows.length - 1, at + delta));
  if (next !== at) panels.select({ session: rows[next].key });      // passing over: never an explicit open
}

/**
 * ↵: type in the selected session when its terminal is live, else open it (the explicit open, which
 * restarts a session that is not running: the pane says so before). With nothing selected, the start card's
 * «Resume where I left»: the last session selected, opened as a press on its row, while the list holds it. With the
 * agent view's row lit, the keys go to the pane and nothing is sent.
 */
function typeOrOpen() {
  if (viewRow.lit(current)) return viewRow.toPane();                 // the view's row lit: its pane, nothing sent
  const key = current.view.selected;                                 // the selected row
  const last = current.view.last;                                    // the last one selected, kept with none
  if (!key && last && current.rows.some((r) => r.key === last)) return openRow(last);  // resumed, as the card says
  if (!key) return say("no session is selected");                    // nothing to type into
  const t = current.terminal;                                        // what the pane runs
  if (t.kind === "attach" && t.session === key && t.alive) return (panels.closeOpen(), t.card ? focusWhenLive(key) : focusTerminal());  // live, or once its loader goes
  opening = true;                                                    // the key map waits for the answer
  panels.select({ session: key, open: true }).then((answer) => {    // the explicit open, a panel closed first
    opening = false;                                                 // answered
    if (answer.ok) focusWhenLive(key); else say(refused("select", answer.error));  // then type, or say why not
  });
}

/**
 * Give the terminal the keys once the state shows a pty of row `key` (its pushed state may arrive after the answer),
 * for at most `FOCUS_WAIT_MS`; until then, and when it never does (a card), the focus stays where it is.
 * @param {string} key the row opened
 */
function focusWhenLive(key) {
  wanted.key = key;                                                  // this row's pty
  wanted.until = Date.now() + FOCUS_WAIT_MS;                         // for so long
  takeFocus();                                                       // it may show already
}

/**
 * The focus to the terminal when the last pushed state shows a pty of the row asked for (and it is still the
 * selection); after every module drew that state, so that the widget is displayed again.
 */
function takeFocus() {
  if (!wanted.key || !current) return;                               // nothing asked
  if (Date.now() > wanted.until) { wanted.key = null; return; }      // too late: the focus stays
  const t = current.terminal;                                        // the pane as pushed
  if (!t.kind || t.card || t.session !== wanted.key || current.view.selected !== wanted.key) return;  // not yet: no pty, or its loader
  wanted.key = null;                                                 // once
  queueMicrotask(focusTerminal);                                     // after this push is drawn
}

/**
 * Esc (`page:back`): the filter's line closes; else an open panel closes exactly as its own Esc closes it (the focus
 * to the terminal); else the edit mode is left; else `unfold` is sent and the backend decides (what the last
 * fold hid, the three wings, or nothing while something is shown). The page holds no rule about when to unfold.
 */
function back() {
  if (modes.closeLine()) return;                                     // the filter's line was open: closed
  if (panels.closeOpen(true)) return;                                // a panel was open: closed
  if (modes.leaveMode()) return;                                     // the edit mode was on: left
  panels.unfold().then((answer) => { if (!answer.ok) say(refused("unfold", answer.error)); });  // the backend decides
}

/**
 * Ask the page to put the focus in the terminal.
 */
function focusTerminal() {
  document.dispatchEvent(new CustomEvent("ade:focus", { detail: "terminal" }));  // `js/main` routes it
}

