// The «another folder» field of the new-session panel as a shell's line. The backend decides everything
// (`folders`, `model/complete`): the dim line, the
// grey rest, what →, End, Tab and Enter write, whether Tab opens the list; this module draws its answer and forwards
// the keys. Typing asks after a short pause and draws the dim line (a line of its own under the box, one line high
// always) and the grey rest; no list opens while typing. Tab acts on the answer of the field's text as it is now and
// is the only key that opens the list (`js/folder_list`), which Tab then walks (`js/folder_walk`); Tab never leaves the
// field. A key pressed while an answer is awaited waits for it. Enter is the panel's (`panel_new.start`: «complete
// first, then start»), except on a highlighted row of the open list. The browse control: `pick-folder`.
import { sendCommand } from "./api.js";                              // the one way out
import { control, icon } from "./look.js";                           // the small control and its icon
import { fitMiddle } from "./middle_cut.js";                         // the dim line cut in its middle
import * as list from "./folder_list.js";                            // the list Tab opens
import * as walk from "./folder_walk.js";                            // Tab's walk through the rows
import * as host from "./shell_bridge.js";                          // the host window's own dialog

const PAUSE_MS = 150;                                                // typing settles this long before a read
const WAITING = new Set(["Tab", "ArrowRight", "End", "ArrowDown", "ArrowUp", "Enter", "Escape"]);  // keys that wait

/**
 * Wrap the field: its box (the field over its grey rest, then the browse control at the right), the dim line under
 * it, the folder dialog's words, and the list's element, with the field's keys. Nothing is read until the person
 * types or presses Tab.
 * @param {HTMLInputElement} field the «another folder» input (`.other-folder`)
 * @returns {{box: HTMLElement, said: HTMLElement, note: HTMLElement, list: HTMLElement, browse: HTMLElement,
 *   settled: function(): Promise<object|null>, write: function(string): void}} placed by the panel, one under the
 *   other (`browse` shown only where there is a dialog); `settled` gives the answer of the field's text once the keys
 *   pressed before have acted; `write` puts a text in the field and closes the list
 */
export function attach(field) {
  const s = { field, answer: null, answerFor: null, asked: null, pending: null, chain: Promise.resolve(), busy: 0,
              timer: 0, walk: null, quiet: false, replaying: false };
  const browse = control(icon("folder-open"), "Choose a folder…", () => pick(s));  // the system's folder dialog
  browse.classList.add("browse");                                    // at the box's right end
  browse.hidden = true;                                              // drawn only where there is a dialog
  browse.addEventListener("mousedown", (event) => event.preventDefault());  // the field keeps, or takes, the focus
  s.ghost = ghost();                                                 // the grey rest, under the field's text
  const over = div("other-field");                                   // the field over its grey rest
  over.append(s.ghost, field);                                       // the field drawn last: on top
  const box = div("other-box");                                      // the prompt box's rules (panel.css)
  box.append(over, browse);                                          // the field, then the icon
  s.said = div("folder-said");                                       // the dim line: where the next Enter leads
  new ResizeObserver(() => fitSaid(s)).observe(s.said);              // another width: cut again
  list.build(s, (name) => into(s, name));                            // the list, a press on a row goes into it
  field.addEventListener("input", () => typed(s));                   // typing: read after the pause
  field.addEventListener("keydown", (event) => onKey(s, event));     // before the panel's own keys
  field.addEventListener("blur", () => list.close(s));               // the list goes with the focus
  for (const name of ["keyup", "click", "scroll", "select"]) field.addEventListener(name, () => drawGhost(s));  // the cursor
  s.note = div("folder-note");                                       // the dialog's words, under the dim line (dim)
  return { box, said: s.said, note: s.note, list: s.list, browse, settled: () => queue(s, () => answerNow(s)),
           write: (text) => write(s, text) };                        // for the panel
}

/**
 * Ask `folders` for a text now.
 * @param {string} text the field's text at that moment
 * @returns {Promise<object>} the table's answer (`model/complete.FolderMatchState` as its result)
 */
export function ask(text) {
  return sendCommand("folders", { typed: text });                    // read by the backend
}

/**
 * The person typed: the list closes, the old grey goes, the text is read after the pause. A text this module writes
 * is not taken for typing.
 * @param {object} s the field's state
 */
function typed(s) {
  if (s.quiet) return;                                               // written here: read by the writer
  clearTimeout(s.timer);                                             // the pause starts again
  list.close(s);                                                     // a typed character closes the list
  drawGhost(s);                                                      // the old grey is not this text's
  s.timer = setTimeout(() => answerNow(s), PAUSE_MS);                // once typing settles
}

/**
 * The answer of the field's text as it is now: the one held, the one awaited, or a new one asked; drawn when it
 * arrives while the text is still the field's.
 * @param {object} s the field's state
 * @returns {Promise<object>} `{ok, result}` or `{ok: false, error}`
 */
function answerNow(s) {
  const text = s.field.value;                                        // as it is now
  if (s.answer && s.answerFor === text) return Promise.resolve(s.answer);  // held
  if (s.pending && s.asked === text) return s.pending;               // awaited
  clearTimeout(s.timer);                                             // asked now: no read pending
  s.asked = text;                                                    // the answer that counts
  s.pending = ask(text).then((answer) => {                           // read by the backend
    if (s.asked === text) [s.answer, s.answerFor, s.pending] = [answer, text, null];  // held for this text
    if (s.field.value === text) drawAnswer(s, answer);               // still the field's: drawn
    return answer;                                                   // for the key that waits
  });
  return s.pending;                                                  // awaited
}

/**
 * Run `act` after the keys pressed before it have acted.
 * @param {object} s the field's state
 * @param {function(): (Promise|void)} act what a key does
 * @returns {Promise} its end
 */
function queue(s, act) {
  s.busy += 1;                                                       // a key waits
  const run = s.chain.then(act).finally(() => { s.busy -= 1; });     // in order
  s.chain = run.catch(() => null);                                   // one failure stops no later key
  return run;                                                        // for the caller
}

/**
 * The field's keys. Tab is always the field's; →, End, ↓, ↑, Enter and Esc wait while a key waits, and a key the field
 * does not take then is handed to the panel as pressed.
 * @param {object} s the field's state
 * @param {KeyboardEvent} event the key
 */
function onKey(s, event) {
  if (s.replaying) return;                                           // handed on: the panel's
  const key = event.key, back = event.shiftKey;                      // the key; Shift
  if ((key === "ArrowRight" || key === "End") && !atEnd(s.field)) return;  // the cursor moves: the browser's
  if (s.busy && WAITING.has(key)) return take(event, () => queue(s, () => act(s, key, back) || handOn(s, key, back)));
  const now = act(s, key, back, true);                               // what the field does with it, if anything
  if (now) take(event, () => queue(s, now));                         // taken, in order
}

/**
 * What the field does with a key, or null when the panel's keys take it (↓ ↑ Enter Esc with the list closed).
 * @param {object} s the field's state
 * @param {string} key the key's name
 * @param {boolean} back Shift held
 * @param {boolean} [later] return the action instead of running it
 * @returns {function|Promise|null} the action (later), its run, or null
 */
function act(s, key, back, later = false) {
  const open = list.isOpen(s), delta = { ArrowDown: 1, ArrowUp: -1 }[key];  // the list; a move
  let run = null;                                                    // the field's action, if any
  if (key === "Tab") run = () => tab(s, back);                       // completes, opens, or walks
  else if (key === "ArrowRight" || key === "End") run = () => right(s);  // what the dim line says
  else if (open && delta) run = () => (s.walk ? walk.step(s, delta, quietly) : list.move(s, delta));  // in the list
  else if (open && key === "Enter" && !back && s.at >= 0) run = () => into(s, s.listed.names[s.at]);  // into it
  else if (open && key === "Escape") run = () => { if (s.walk) walk.back(s, quietly); list.close(s); };  // closed
  if (!run || later) return run;                                     // the action, or the panel's
  return run() || true;                                              // run now
}

/**
 * A key the field did not take after waiting: pressed again for the panel's keys only.
 * @param {object} s the field's state
 * @param {string} key the key's name
 * @param {boolean} back Shift held
 */
function handOn(s, key, back) {
  s.replaying = true;                                                // the field lets it pass
  s.field.dispatchEvent(new KeyboardEvent("keydown", { key, shiftKey: back, bubbles: true, cancelable: true }));
  s.replaying = false;                                               // the field's again
}

/**
 * Tab: with the list open, the walk; else the answer of the text now, what it writes, and the list when it opens.
 * @param {object} s the field's state
 * @param {boolean} back Shift+Tab
 */
async function tab(s, back) {
  if (list.isOpen(s)) return walk.step(s, back ? -1 : 1, quietly);   // the walk
  const answer = await answerNow(s);                                 // the text's own answer
  if (!answer.ok) return;                                            // refused: its words are on the dim line
  const r = answer.result;                                           // `FolderMatchState`
  if (r.completed !== null) quietly(s, r.completed);                 // what Tab writes
  if (r.opens) list.open(s, r);                                      // the list, laid over
}

/**
 * → or End at the end: what the dim line says, written, when the answer says so.
 * @param {object} s the field's state
 */
async function right(s) {
  const answer = await answerNow(s);                                 // the text's own answer
  if (answer.ok && answer.result.suggested !== null) write(s, answer.result.suggested);  // the dim line's folder
}

/**
 * A key taken by the field: not the browser's, not the panel's.
 * @param {KeyboardEvent} event the key
 * @param {function(): void} then what it does
 */
function take(event, then) {
  event.preventDefault();                                            // no focus move, no character
  event.stopPropagation();                                           // the panel's keys are not asked
  then();                                                            // done
}

/**
 * Write `text` in the field (the panel's command line follows it) without taking it for typing; the open list stays
 * and its highlight is drawn; the dim line follows the text written.
 * @param {object} s the field's state
 * @param {string} text the new text
 */
function quietly(s, text) {
  s.field.value = text;                                              // written
  s.field.scrollLeft = s.field.scrollWidth;                          // its end in view, as typing leaves it
  s.quiet = true;                                                    // not a typed key
  s.field.dispatchEvent(new Event("input"));                         // the panel's command line follows
  s.quiet = false;                                                   // the person's keys are read again
  list.draw(s);                                                      // the highlight moved (an open list)
  answerNow(s);                                                      // the dim line of the new text
}

/**
 * Write `text` and close the list (→, End, a row gone into, the dialog's folder, the panel's «complete first»).
 * @param {object} s the field's state
 * @param {string} text the new text
 */
function write(s, text) {
  list.close(s);                                                     // closed
  quietly(s, text);                                                  // written, its dim line asked
}

/**
 * Go into a row of the list: the field takes it after the directory as typed (`typed_directory`: empty for whole
 * paths, `~/…` stays under `~`), and its `/`.
 * @param {object} s the field's state
 * @param {string} name the row
 */
function into(s, name) {
  write(s, `${s.listed.typed_directory}${name}/`);                   // as typed, then the row
}

/**
 * The browse control: the system's folder dialog, opened by the backend at the field's text (else the home), or the
 * host window's own (`js/shell_bridge`) when there is one. While it is open the words say so; the folder
 * chosen goes into the field as the person reads it; a cancel says nothing; a refusal (another one open, a dialog
 * that could not open, the bound) is said in the words it answers.
 * @param {object} s the field's state
 */
function pick(s) {
  s.field.focus();                                                   // the field is the chosen one
  say(s, "choosing a folder…");                                      // until it answers
  const typedNow = s.field.value.trim();                             // where it opens
  const asked = host.has() ? viaHost(typedNow) : sendCommand("pick-folder", typedNow ? { start: typedNow } : {});
  asked.then((answer) => {
    if (!s.field.isConnected) return;                                // the panel closed meanwhile
    if (!answer.ok) return say(s, answer.error);                     // the backend's words
    say(s, "");                                                      // answered
    if (answer.result.path === null) return;                         // cancelled: nothing more
    s.field.focus();                                                 // the field takes it
    write(s, answer.result.shown);                                   // as read; the start makes it absolute
  });
}

/**
 * The host window's dialog, answered as `pick-folder` answers: it opens at the field's text made absolute by the
 * backend (`folders`'s `absolute`: the dialog does not read `~`), and the folder chosen is read once more through
 * `folders`, which says it as the person reads it (`shown`). No path rule here: the backend says both forms.
 * @param {string} typedNow the field's text
 * @returns {Promise<object>} `{ok, result: {path, shown}}`, `{ok, result: {path: null}}` or `{ok: false, error}`
 */
async function viaHost(typedNow) {
  const start = typedNow ? await ask(typedNow) : null;               // the text, absolute
  const chosen = await host.chooseFolder(start && start.ok ? start.result.absolute || "" : "");  // "": the home
  if (chosen.error !== undefined) return { ok: false, error: chosen.error };  // its words
  if (chosen.path === null) return { ok: true, result: { path: null } };  // cancelled
  const read = await ask(chosen.path);                               // as the person reads it
  const shown = read.ok && read.result.shown ? read.result.shown : chosen.path;  // unread: as chosen
  return { ok: true, result: { path: chosen.path, shown } };         // as `pick-folder` answers
}

/**
 * Draw an answer of the field's own text: the dim line (or the refusal's words) and the grey rest; the panel hears
 * it (`folder:answer`), for its command line.
 * @param {object} s the field's state
 * @param {object} answer `{ok, result}` or `{ok: false, error}`
 */
function drawAnswer(s, answer) {
  const said = answer.ok ? answer.result.said : answer.error;        // the backend's words, either way
  if (s.said.dataset.line !== said) { s.said.dataset.line = s.said.title = said; fitSaid(s); }  // when it changed
  drawGhost(s);                                                      // the grey rest of this answer
  s.field.dispatchEvent(new CustomEvent("folder:answer", { detail: answer.ok ? answer.result : null }));
}

/**
 * The dim line on one line: whole when it fits, else its middle cut with «…» (its whole text in `data-line`).
 * @param {object} s the field's state
 */
function fitSaid(s) {
  if (s.said.dataset.line === undefined || !s.said.isConnected) return;  // nothing read yet, or the panel closed
  fitMiddle(s.said, "", s.said.dataset.line, "");                    // where Enter leads, cut to fit
}

/**
 * Say `text` under the dim line (an empty text takes no room).
 * @param {object} s the field's state
 * @param {string} text the words
 */
function say(s, text) {
  if (s.note.textContent !== text) s.note.textContent = text;        // when it changed
}

/**
 * Whether the field's cursor stands at the end of its text, with nothing selected.
 * @param {HTMLInputElement} f the field
 * @returns {boolean} at the end
 */
function atEnd(f) {
  return f.selectionStart === f.value.length && f.selectionEnd === f.value.length;  // nothing after it
}

/**
 * Draw the grey rest: the typed text, invisible, then the rest dim, scrolled as the field's own text is; shown while
 * the field has the focus, its cursor at the end, and the answer is its text's own.
 * @param {object} s the field's state
 */
function drawGhost(s) {
  const f = s.field, a = s.answerFor === f.value ? s.answer : null;  // the text's own answer
  const rest = a && a.ok && a.result.suggestion && document.activeElement === f && atEnd(f) ? a.result.suggestion : "";
  const [typedPart, restPart] = s.ghost.children;                    // its two parts
  const text = rest ? f.value : "";                                  // under the field's own text
  if (typedPart.textContent !== text) typedPart.textContent = text;  // transparent, takes its room
  if (restPart.textContent !== rest) restPart.textContent = rest;    // dim, after it
  s.ghost.scrollLeft = f.scrollLeft;                                 // where the field's text stands
}

/**
 * The grey rest's element: the typed text (drawn transparent, to take its room), then the rest.
 * @returns {HTMLElement} placed under the field
 */
function ghost() {
  const el = div("other-ghost");                                     // under the field, the same font and padding
  el.setAttribute("aria-hidden", "true");                            // the field says what it holds
  for (const cls of ["ghost-typed", "ghost-rest"]) el.append(Object.assign(document.createElement("span"), { className: cls }));
  return el;                                                         // placed by `attach`
}

/**
 * A div with its classes.
 * @param {string} cls its classes
 * @returns {HTMLElement} the div
 */
function div(cls) {
  const el = document.createElement("div");                          // a block
  el.className = cls;                                                // styled by panel.css
  return el;                                                         // placed by the caller
}
