// The new-session panel's choice of a model and an effort: one row «Model and effort» that says what a start runs
// with («Auto» when neither is named, else the two words joined by « · », `auto` for the one not named, in the text
// colour and strong) and a dim chevron, folded at every opening; under it, while it is folded and both are auto, one
// dim line says what Auto is. A press on it opens it: the rows `Model` and `Effort`, indented, each its word then its
// values with `auto` first, drawn as the settings panel draws `Corners` (the chosen value inverse, the others plain,
// none greyed; the measures restated in panel.css); a second press folds it. A closed fold is built and hidden.
// The lists and the person's last choice are the backend's (`state.settings.models`, `efforts`, `values.last_model`,
// `last_effort`); a row shows the pushed value (none kept: `auto`) until one of its values is pressed, and a press
// stays until the panel is built again. `js/panel_new` places the rows, asks `chosen()` for its launch line and its
// `start`, and decides nothing more; nothing is decided here either. A start's arguments are built here once
// (`startArgs`), for the panel's start (given `chosen()`) and for a session row's «New session in <folder>»
// (`js/start_here`, given the last choice as pushed: a press here belongs to the panel and is never read there).
// Keys on a row that has the focus (Tab from the prompt reaches «Model and effort»): on it, → opens it and ← folds it,
// the focus staying there; on `Model` and `Effort`, ← → choose the value before or after (`auto` the first). Tab and ↓
// walk on (folded: the prompt next by Tab; opened: `Model`, `Effort`, then the prompt by Tab), Shift+Tab and ↑ walk
// back (from «Model and effort» to the prompt); ↓ on the last row stays. Those keys stop here, before the panel's own
// handler. Every other key goes on to it (Enter starts, Esc cancels).
import { icon, span } from "./look.js";                              // the look's small builders

export const AUTO = "auto";                                          // the wire's word for no value (model/settings)
const ROWS = [                                                       // the two rows, in their order
  { name: "model", word: "Model", list: "models", last: "last_model" },  // `auto` `haiku` `sonnet` `opus` `fable`
  { name: "effort", word: "Effort", list: "efforts", last: "last_effort" },  // `auto` `low` … `max`
];
const NOTE = "Auto: Claude Code's own default model and effort";     // the dim line under the folded row
const offered = { model: [], effort: [] };                           // the values of each row, as pushed
const last = { model: null, effort: null };                          // the person's last choice, as pushed
const pressed = { model: null, effort: null };                       // a value pressed since the rows were built
let rows = null;                                                     // the fold, the note and the two rows, by name
let open = false;                                                    // the fold opened since the rows were built
let changedChoice = null;                                            // the panel's redraw, after a press
let prompt = null;                                                   // where ↑ and Shift+Tab lead from the first row

/**
 * The rows, built for a panel that opens: folded, nothing pressed yet, what was pushed shown.
 * @param {function(): void} onChange called after a press changed what a row shows
 * @param {HTMLElement} back the field the keys go back to (the prompt)
 * @returns {HTMLElement[]} the fold, its note and the two rows, in order, to be placed by the panel
 */
export function build(onChange, back) {
  changedChoice = onChange;                                          // the launch line follows
  prompt = back;                                                     // the field before the rows
  open = false;                                                      // folded at every opening
  rows = { fold: line("model-effort", "Model and effort", "button"), note: document.createElement("div") };
  rows.note.className = "choice-note";                               // dim, under the folded row
  rows.note.textContent = NOTE;                                      // what Auto is
  rows.fold.lastChild.append(span("choice-value"));                  // «Auto», or the two words
  rows.fold.addEventListener("mousedown", (event) => event.preventDefault());  // the focus stays where it was
  rows.fold.addEventListener("click", () => fold(!open));            // a press opens it, a second folds it
  for (const r of ROWS) {                                            // each row
    pressed[r.name] = null;                                          // nothing pressed in a new panel
    rows[r.name] = line(r.name, r.word, "radiogroup");               // its word | its values
    rows[r.name].classList.add("choice-inner");                      // indented under the fold
  }
  draw();                                                            // what was pushed
  return [rows.fold, rows.note, ...ROWS.map((r) => rows[r.name])];   // in order
}

/**
 * Take what was pushed: the two lists and the last choice; drawn while the panel is open.
 * @param {object} settings `model/state.SettingsState`
 */
export function render(settings) {
  for (const r of ROWS) {                                            // each row
    offered[r.name] = settings[r.list] || [];                        // its values, in order
    last[r.name] = settings.values[r.last] ?? null;                  // the person's, or none yet
  }
  if (rows && rows.fold.isConnected) draw();                         // open: drawn again
}

/**
 * What the rows show now: what `start` is sent, and what the launch line says.
 * @returns {{model: (string|null), effort: (string|null)}} each named value, or null for `auto`
 */
export function chosen() {
  return { model: named("model"), effort: named("effort") };         // a press, else what was pushed
}

/**
 * A start's arguments, the one rule for every start the page sends (`start`): the folder, the first prompt when there is
 * one, and always both the model and the effort, each a named value or `auto` (no value: Claude Code's own default).
 * Never `select`: a person's start in the pane is selected by the backend.
 * @param {string} where the folder, absolute
 * @param {string} prompt the first prompt, or empty for none
 * @param {{model: (string|null), effort: (string|null)}} choice each named value, or null for `auto`
 * @returns {object} the arguments: `{folder, prompt?, model, effort}`
 */
export function startArgs(where, prompt, choice) {
  const args = { folder: where };                                    // where it runs
  if (prompt) args.prompt = prompt;                                  // optional
  args.model = choice.model || AUTO;                                 // a named model, or `auto`
  args.effort = choice.effort || AUTO;                               // the same for the effort
  return args;                                                       // sent as they are
}

/**
 * One 40 px line of the choice: its word at the left, its end at the right; it takes the focus by Tab.
 * @param {string} name `model-effort`, `model` or `effort` (read by the checks)
 * @param {string} word its word
 * @param {string} role `button` (the fold) or `radiogroup` (a row of values)
 * @returns {HTMLElement} the line
 */
function line(name, word, role) {
  const el = document.createElement("div");                          // one 40 px line (panel.css)
  el.className = role === "button" ? "choice-line choice-fold" : "choice-line";  // its word | its end
  el.dataset.row = name;                                             // read by the checks
  el.tabIndex = 0;                                                   // reached by Tab
  el.setAttribute("role", role);                                     // read as a fold, or as one choice
  el.setAttribute("aria-label", word);                               // its name
  el.append(span("choice-word", word), span("choice-end"));          // left to right
  el.addEventListener("keydown", (event) => onKey(event, name));     // ← → ↑ ↓ Tab, before the panel's own
  return el;                                                         // placed by `build`
}

/**
 * The value a row shows: its press, else the last choice as pushed, else `auto`.
 * @param {string} name `model` or `effort`
 * @returns {string} the value
 */
function shown(name) {
  return pressed[name] ?? last[name] ?? AUTO;                        // a push never undoes a press
}

/**
 * The value a row shows as a start passes it: a named one, or null for `auto`.
 * @param {string} name `model` or `effort`
 * @returns {string|null} the value, or null
 */
function named(name) {
  const value = shown(name);                                         // as drawn
  return value === AUTO ? null : value;                              // `auto` passes nothing
}

/** Draw the fold's value and chevron, the note, and each row's values (the shown one inverse) when they changed. */
function draw() {
  const auto = shown("model") === AUTO && shown("effort") === AUTO;  // neither named
  const value = auto ? "Auto" : `${shown("model")} · ${shown("effort")}`;  // what a start runs with
  const end = rows.fold.lastChild, key = JSON.stringify([value, open]);  // the fold's end; what it is drawn from
  if (end.dataset.drawn !== key) {                                   // changed
    end.dataset.drawn = key;                                         // drawn from now on
    end.firstChild.textContent = value;                              // «Auto», or `opus · auto`
    end.replaceChildren(end.firstChild, icon(open ? "chevron-down" : "chevron-right"));  // the chevron, dim
    rows.fold.setAttribute("aria-expanded", String(open));           // opened or folded
  }
  rows.note.hidden = open || !auto;                                  // under the folded row, while both are auto
  for (const r of ROWS) {                                            // each row
    rows[r.name].hidden = !open;                                     // built, hidden while folded
    const values = rows[r.name].lastChild, chosenValue = shown(r.name);  // its values' place; the shown one
    const drawn = JSON.stringify([offered[r.name], chosenValue]);    // what it is drawn from
    if (values.dataset.drawn === drawn) continue;                    // drawn already
    values.dataset.drawn = drawn;                                    // drawn from now on
    values.replaceChildren(...[AUTO, ...offered[r.name]].map((v) => valueButton(r.name, v, v === chosenValue)));
  }
}

/**
 * One value of a row: a press chooses it and leaves the focus where it was.
 * @param {string} name the row
 * @param {string} value its word
 * @param {boolean} isChosen drawn inverse
 * @returns {HTMLElement} the button
 */
function valueButton(name, value, isChosen) {
  const el = span(`choice-btn${isChosen ? " chosen" : ""}`, value);  // panel.css
  el.dataset.value = value;                                          // read by the checks
  el.setAttribute("role", "radio");                                  // one of the row's
  el.setAttribute("aria-checked", String(isChosen));                 // whether it is the one shown
  el.addEventListener("mousedown", (event) => event.preventDefault());  // the focus stays in its field
  el.addEventListener("click", () => choose(name, value));           // chosen
  return el;                                                         // placed by `draw`
}

/**
 * A value pressed (by the pointer or ← →): kept until the panel is built again, drawn, and the panel told.
 * @param {string} name the row
 * @param {string} value the value (`auto` included)
 */
function choose(name, value) {
  pressed[name] = value;                                             // a later push does not undo it
  draw();                                                            // inverse, and the fold's value
  if (changedChoice) changedChoice();                                // the launch line says it
}

/**
 * Open or fold the row; a row of values that held the focus gives it to the fold as it hides.
 * @param {boolean} toOpen opened (true) or folded
 */
function fold(toOpen) {
  if (open === toOpen) return;                                       // as it is already
  const inside = [rows.model, rows.effort].includes(document.activeElement);  // a hidden row would keep the keys
  open = toOpen;                                                     // the press
  draw();                                                            // the rows shown or hidden
  if (inside && !open) rows.fold.focus();                            // the keys stay in the panel
}

/**
 * The keys of a row with the focus: on the fold ← → fold and open it, on a row ← → choose; Tab ↓ Shift+Tab ↑ move;
 * the rest goes on to the panel.
 * @param {KeyboardEvent} event the key
 * @param {string} name `model-effort`, `model` or `effort`
 */
function onKey(event, name) {
  const key = event.key, forward = key === "ArrowDown" || (key === "Tab" && !event.shiftKey);  // which way
  if ((key === "ArrowLeft" || key === "ArrowRight") && name === "model-effort") fold(key === "ArrowRight");  // the fold
  else if (key === "ArrowLeft" || key === "ArrowRight") step(name, key === "ArrowRight" ? 1 : -1);  // a value
  else if (key === "Tab" || key === "ArrowUp" || key === "ArrowDown") move(name, forward, key === "Tab");  // a row
  else return;                                                       // Enter, Esc, typing: the panel's own
  event.preventDefault();                                            // no cursor, no browser focus move
  event.stopPropagation();                                           // the panel's ↑ ↓ never see it
}

/**
 * The value before or after the shown one (`auto` is the first), held at the list's ends.
 * @param {string} name the row
 * @param {number} by +1 or -1
 */
function step(name, by) {
  const values = [AUTO, ...offered[name]], at = values.indexOf(shown(name));  // the list; where the shown one is
  const next = at < 0 ? (by > 0 ? 0 : values.length - 1) : Math.max(0, Math.min(values.length - 1, at + by));
  if (values[next] !== shown(name)) choose(name, values[next]);      // a change only
}

/**
 * The focus to the next row, or back: the prompt before the fold; after the last row shown, the prompt again by Tab
 * (the keys stay in the panel) and nowhere by ↓.
 * @param {string} name the row with the focus
 * @param {boolean} forward Tab or ↓
 * @param {boolean} tab the key was Tab
 */
function move(name, forward, tab) {
  const walk = open ? ["model-effort", "model", "effort"] : ["model-effort"];  // the rows shown, in order
  const at = walk.indexOf(name) + (forward ? 1 : -1);                // the next place
  if (at >= 0 && at < walk.length) return rows[walk[at] === "model-effort" ? "fold" : walk[at]].focus();  // a row
  if (!forward || tab) prompt.focus();                               // back to the prompt
}
