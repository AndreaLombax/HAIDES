// The edit mode's act on every session row at once (in the person's words: «a delete button (maybe red in palette
// with HAIDES) after the lens when pressing edit mode? So it's clear it's a nuke option»): a trash in the Sessions head
// after the filter's lens, in the palette's `red`, drawn only while the mode is on (`#sessions.editing`, edit.css)
// and always then, a session row listed or none. Pressed twice, as a row's trash (`js/edit`): a first press with a
// session row drawn arms it for five seconds (`WAIT_MS`): the control lit, every session row's trash red (`#sessions.all-armed`,
// edit.css; never the agent view's), what follows the control in the head kept in its room but not drawn, and over that
// room the armed words, the longest of «again to hide all · esc» and «again · esc» that fits the room measured once,
// else none. The second press sends `hide-all` once; the control stays lit and takes no press until the answer; a
// refusal is said, and so are the rows that failed, joined as the history joins them. The pending press is cancelled
// by the five seconds, any key but a window chord (Esc then does nothing else), a press anywhere but on this control,
// leaving the mode, a change of the selection or of the filter, any change of the set of session rows drawn, and a
// row's own first press (`ade:edit-armed`); a first press here cancels a row's (`edit.cancelArmed`) and a pending key
// (`js/twice`). The words never enter the head's fitting (`js/sessions_head`): nothing left of the control changes
// between the two presses, so the control does not move under the pointer.
import { sendCommand } from "./api.js";                              // the one way out
import * as edit from "./edit.js";                                   // the mode; a row's pending press
import { chordOf } from "./keys.js";                                 // a key's name in the key map
import { refused, say } from "./keymenu.js";                         // an answer the person should read
import { control, icon, span } from "./look.js";                     // the look's small builders
import { getState, subscribe } from "./store.js";                    // the last push: the rows, the view, the chords
import * as twice from "./twice.js";                                 // a pending key, cancelled at a first press
import { WAIT_MS } from "./twice.js";                                // a second press's five seconds

const HINT = "Hide every session listed: each goes to the history, where it can be restored; running ones are stopped "
  + "(pressed twice)";                                               // the control's hint
const WORDS = ["again to hide all · esc", "again · esc"];             // the armed words, the longest first
const MODIFIERS = new Set(["Shift", "Control", "Alt", "Meta", "AltGraph", "CapsLock", "NumLock", "OS"]);  // no key
let ctl = null;                                                      // the head's control
let words = null;                                                    // the armed words, after it
let armed = null;                                                    // {keys, selected, filter, timer}: pressed once
let busy = false;                                                    // sent: no press until the answer

/**
 * The head's two parts, built once (`js/sessions_head` places them after the lens, in the controls' group): the
 * control, then the armed words' element (drawn over the room after it, edit.css).
 * @returns {HTMLElement[]} the control, then the words
 */
export function headParts() {
  ctl = control(icon("trash"), HINT, press);                         // its two presses
  ctl.classList.add("hide-all");                                     // named for the sheet and the checks
  ctl.addEventListener("mousedown", (ev) => ev.preventDefault());    // the focus stays where it was
  words = span("hide-all-words");                                    // empty until a first press
  return [ctl, words];                                               // placed by `js/sessions_head`
}

/**
 * The keys of the session rows the list draws now, in order: all of them, or the filter's while its line is open (as
 * `js/sessions` draws them; the backend's `drawn_rows` reads the same).
 * @param {object|null} state `model/state.State`, or null before the first push
 * @returns {string[]} the keys
 */
function drawnKeys(state) {
  if (!state) return [];                                             // nothing pushed yet
  if (state.view.filter === null) return state.rows.map((row) => row.key);  // the whole list
  const listed = new Set(state.rows.map((row) => row.key));          // the rows pushed
  return state.search.keys.filter((key) => listed.has(key));        // the results, as drawn
}

/**
 * A press of the control: ignored while an answer is awaited or outside the mode; a second within five seconds sends
 * `hide-all`; a first arms it when a session row is drawn (none: nothing).
 */
function press() {
  if (busy || !edit.isOn()) return;                                  // inert, or not drawn
  if (armed) {                                                       // its second press
    disarm();                                                        // spent
    return send();                                                   // once
  }
  const state = getState(), keys = drawnKeys(state);                 // what would go
  if (!keys.length) return;                                          // nothing to hide: nothing armed
  edit.cancelArmed();                                                // one pending press on the page
  twice.cancel();                                                    // a pending key too
  armed = { keys: keys.join("\n"), selected: state.view.selected, filter: state.view.filter,
    folder: state.view.only_folder ?? null, timer: setTimeout(disarm, WAIT_MS) };  // as the rows were red; 5 s
  draw();                                                            // the rows red, the words
}

/**
 * Send `hide-all` once; the control lit and inert until the answer; a refusal said, and the rows that failed.
 */
function send() {
  busy = true;                                                       // presses ignored meanwhile
  ctl.classList.add("on");                                           // lit
  sendCommand("hide-all").then((answer) => {                         // every drawn row, hidden
    busy = false;                                                    // pressable again
    ctl.classList.remove("on");                                      // as at rest
    if (!answer.ok) say(refused("hide-all", answer.error));          // refused: said
    else if (answer.result.failed.length) say(refused("hide-all", answer.result.failed
      .map((f) => f.error).join(" · ")));                            // those not hidden, in their own words
  });
}

/**
 * Forget the pending press, if any: the rows' trashes, the head and the control as at rest.
 */
function disarm() {
  if (!armed) return;                                                // nothing armed
  clearTimeout(armed.timer);                                         // its time too
  armed = null;                                                      // forgotten
  draw();                                                            // drawn at rest
}

/**
 * The pending press drawn, or taken away: `#sessions.all-armed` (the rows' trashes red, the head after the control
 * kept but not drawn), the control lit, the words that fit.
 */
function draw() {
  document.getElementById("sessions").classList.toggle("all-armed", armed !== null);  // the sheet's rules
  ctl.classList.toggle("on", armed !== null || busy);                // lit while pending or sent
  words.textContent = armed ? fitting() : "";                        // the words, or none
}

/**
 * The longest armed words that fit the room after the control, measured now (once, at the first press): from the
 * control's right side to the head's content edge, the words' own gap included; "" when even the short ones do not.
 * @returns {string} the words to draw
 */
function fitting() {
  const head = ctl.closest(".section-head");                         // the line they stand on
  const edge = head.getBoundingClientRect().right - parseFloat(getComputedStyle(head).paddingRight);  // its content
  for (const text of WORDS) {                                        // the longest first
    words.textContent = text;                                        // drawn over the room: nothing moves
    if (words.getBoundingClientRect().right <= edge + 0.5) return text;  // fits whole
  }
  return "";                                                         // never cut, never wrapped: none
}

/**
 * Whether the page changed since the first press in a way that cancels it: the selection, the filter's words or its
 * folder (chosen or let go: the drawn keys alone miss one whose rows were all drawn already), or the set of session
 * rows drawn (a row came, a row left), so that the second press hides exactly the rows that were red.
 * @param {object} state `model/state.State`
 * @returns {boolean} cancelled
 */
function moved(state) {
  return state.view.selected !== armed.selected || state.view.filter !== armed.filter
    || (state.view.only_folder ?? null) !== armed.folder             // the folder chosen or let go
    || drawnKeys(state).join("\n") !== armed.keys;                   // any of the four
}

/**
 * What cancels a pending press besides the time: a push that moved it (`moved`); a key, in the capture phase (Esc
 * then does nothing else; the window's chords act as anywhere); a press anywhere but on the control; leaving the mode;
 * a row's own first press.
 */
function watch() {
  subscribe((state) => { if (armed && moved(state)) disarm(); });   // the selection, the filter, its folder, the rows
  document.addEventListener("keydown", (event) => {                  // a key, wherever the focus is
    if (!armed || MODIFIERS.has(event.key)) return;                  // nothing armed, or no key at all
    const chord = chordOf(event), state = getState();                // the window's chords act as anywhere
    if (chord && state && state.window_keys.includes(chord)) return;  // (zoom, the reserved chord): left alone
    disarm();                                                        // cancelled
    if (event.key === "Escape") { event.preventDefault(); event.stopPropagation(); }  // Esc does nothing else
  }, true);                                                          // capture: before the field's and the map's
  document.addEventListener("pointerdown", (event) => {              // a press anywhere
    if (armed && !(event.target instanceof Node && ctl.contains(event.target))) disarm();  // not on the control
  }, true);                                                          // capture: before the row's listener
  document.addEventListener("ade:edit", (event) => { if (!event.detail) disarm(); });  // the mode left
  document.addEventListener("ade:edit-armed", (event) => { if (event.detail) disarm(); });  // a row pressed once
}

watch();                                                             // once, at load
