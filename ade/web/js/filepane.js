// The file pane in `#filepane`: the open file's diff (`file-diff`) when it is changed, else its text (`file`),
// read-only, as `state.panels.file` says. The region and its 16 px gutter `#handle-file` are shown and hidden by
// `js/layout` alone, from `state.view.file` and the narrow rule (one owner); this module draws inside. The head draws
// the open file's kind (`panels.file.file_kind`, in its kind's colour; with none, the plain file) and says the path;
// the copy (`js/file_copy`, Lucide's `copy`) puts the open file's whole text in the clipboard, the selected row's key
// and the path read at the press as `render` reads them, and answers on itself: once written, its icon is Lucide's
// `check` for 1.5 s (in the accent, accent.css), then `copy` again; a press clears the check and its time at its start,
// so a press again while it shows starts the 1.5 s again and a refusal shows none (the message line says why); an
// answer that comes after another file was opened still copies and shows the check; the control left of the close
// (`x`) shows the file alone or brings the session back (`centre`): the file's column widening to the left, Lucide's
// `panel-right-open`, while the session is shown, and `panel-right-close` while the file is alone (the pane is the
// window's right column); the close sends `close-file` (the HAIDES mark stands in the window's top bar, `js/topbar`,
// never here). The edge peek's right edge (`js/peek`) has the file a fold put away drawn here as a look (`peek`,
// `unpeek`): `peek.css` hides the copy, `×` and «file alone» then. The lines are fetched again when the file, its
// mode, the selection or the Diff tab's panel changes (the checkout changed); a long file stays capped as the backend
// capped it. A failure (or «not built») is said as the table answered it.
import { sendCommand } from "./api.js";                              // the one way out
import * as panels from "./panels.js";                              // `centre`, closing an open panel first
import { div, fileIcon, fillLines } from "./diff.js";                // the file icon; a diff's lines (shared)
import { copyFile } from "./file_copy.js";                          // the copy control's press
import { refused, say } from "./keymenu.js";                         // a refusal, said with its name once
import { control, icon, span } from "./look.js";                     // the look's small builders
import { getState, subscribe } from "./store.js";                    // the pushed state; every one

const SYNTAX = new Set(["keyword", "string", "comment", "number", "name"]);  // the highlighter's five classes
const COPY = "Copy the file";                                        // the copy's hint and name
const ALONE = "Show the file alone";                                 // the control's hint, the session shown
const BACK = "Bring the session back";                               // its hint, the file alone
const OPEN = "panel-right-open";                                     // its icon, the session shown: the column widens
const CLOSE = "panel-right-close";                                   // its icon, the file alone: the column narrows
const CHECKED_MS = 1500;                                             // how long the copy's check stands
let region = null;                                                   // `#filepane`
let copied = null;                                                   // the copy control
let checkTimer = null;                                               // the check's one timer, or null
let head = null;                                                     // the path
let glyph = null;                                                    // the head's icon: the open file's kind
let glyphKind = "";                                                  // the kind it draws ("" the plain file)
let alone = null;                                                    // the control: the file alone, or not
let body = null;                                                     // the lines
let drawn = "";                                                      // what the lines were fetched for
let asking = 0;                                                      // the last fetch's number: older answers drop

/**
 * Build this module's part of the page inside its region, once.
 * @param {HTMLElement} el the region of index.html named in this file's first line
 */
export function mount(el) {
  region = el;                                                       // shown while a file is open
  const top = div("file-head");                                      // 40 px: icon, path, copy, file alone, ×
  head = span("path");                                               // the path, cut with … when narrow
  const close = span("file-close");                                  // 28×28, dim
  close.append(icon("x"));                                           // Lucide's `x`
  close.setAttribute("role", "button");                              // read as a button
  close.setAttribute("aria-label", "Close file");                    // its name
  close.title = "Close file";                                        // its hint
  close.addEventListener("click", () => sendCommand("close-file"));  // the shared view closes it
  alone = control(icon(OPEN), ALONE, () => panels.centre().then((answer) => {  // the other way
    if (!answer.ok) say(refused("centre", answer.error));            // refused: said
  }));
  alone.classList.add("file-alone");                                // left of the close (hidden by the narrow rule)
  copied = control(icon("copy"), COPY, pressed);                     // the whole file to the clipboard
  copied.classList.add("file-copy");                                 // right of the path (hidden in the peek)
  glyph = fileIcon();                                                // a plain file until a kind is pushed
  top.append(glyph, head, copied, alone, close);                     // left to right
  body = div("file-body");                                           // the lines, scrolled by the wheel
  el.replaceChildren(top, body);                                     // the pane's two parts
  subscribe(render);                                                 // drawn at every push
}

/**
 * The copy pressed: the open file of the selected row, read now from the pushed state as `render` reads them; any
 * check cleared at once, and shown again once the text is in the clipboard.
 */
function pressed() {
  const state = getState();                                          // the last push
  if (state.view.file === null) return;                              // no open file: nothing to copy
  face(false);                                                       // a press clears the check and its time
  copyFile(state.view.selected, state.view.file).then((ok) => { if (ok) face(true); });  // written: the check
}

/**
 * The copy's icon: the check, its one timer started again, which puts `copy` back after `CHECKED_MS`; or `copy`
 * now, the timer stopped.
 * @param {boolean} check the check shown
 */
function face(check) {
  clearTimeout(checkTimer);                                          // one timer at most
  checkTimer = check ? setTimeout(() => face(false), CHECKED_MS) : null;  // back to `copy` by itself
  const name = check ? "check" : "copy";                             // the icon it shows now
  if (copied.firstChild.dataset.icon !== name) copied.replaceChildren(icon(name));  // swapped only when it changes
}

/**
 * Draw the pushed state; called at every push. Nothing is decided here.
 * @param {object} state `model/state.State`
 */
export function render(state) {
  if (!region) return;                                               // not mounted
  const path = state.view.file;                                      // the open file, or null (`js/layout` hides it)
  if (path === null) { drawn = ""; return; }                         // closed: fetched again when reopened
  const panel = state.panels.file && state.panels.file.path === path ? state.panels.file : null;  // its facts
  const kind = (panel && panel.file_kind) || "";                    // its kind, as the backend gave it
  if (kind !== glyphKind) {                                          // another kind: drawn again
    const next = fileIcon(kind);                                     // its glyph and colour
    glyph.replaceWith(next);                                         // in the same place
    glyph = next;                                                    // the one drawn now
    glyphKind = kind;                                                // and its kind
  }
  head.textContent = path;                                           // the path, as opened
  head.title = path;                                                 // whole, on hover
  const hidden = state.view.centre === false;                        // the file alone (the shared view)
  alone.classList.toggle("on", hidden);                              // lit while the session is hidden
  const face = hidden ? CLOSE : OPEN;                                // its icon follows what a click does
  if (alone.firstChild.dataset.icon !== face) alone.replaceChildren(icon(face));  // swapped only when it changes
  alone.title = hidden ? BACK : ALONE;                               // its hint follows what a click does
  alone.setAttribute("aria-label", alone.title);                     // and its name
  const key = JSON.stringify([state.view.selected, panel, state.panels.diff]);  // what the lines depend on
  if (key === drawn) return;                                         // nothing new
  drawn = key;                                                       // fetched for this from now on
  if (!panel) { body.replaceChildren(); return; }                    // no facts pushed for it: nothing drawn
  fetchFile(state.view.selected, panel);                             // its diff or its text
}

/**
 * Draw the file the last fold put away, for the edge peek (`js/peek`): its path, and its lines fetched as
 * the pane fetches them (`file-diff` or `file`) for the selected session. Only while the region is hidden: no file is
 * open, so no push draws over it, and the next real open draws whole.
 * @param {{path: string, mode: string, note: object|null}} facts the answer of `folded-file`
 */
export function peek(facts) {
  if (!region) return;                                               // not mounted
  head.textContent = facts.path;                                     // the path, as put away
  head.title = facts.path;                                           // whole, on hover
  drawn = "";                                                        // the next real open fetches again
  fetchFile(getState().view.selected, facts);                        // its diff or its text
}

/**
 * The peek closed: a fetch still under way is not drawn. The region is hidden again; the next real open draws whole.
 */
export function unpeek() {
  asking += 1;                                                       // a later answer finds another number
}

/**
 * Fetch the file's diff (`file-diff`) or text (`file`) and draw it, unless another fetch started since.
 * @param {string} session the selected row's key
 * @param {{path: string, mode: string, note: object|null}} panel `model/state.FilePaneState`
 */
async function fetchFile(session, panel) {
  const mine = ++asking;                                             // this fetch's number
  const notes = panel.note ? [problem(panel.note)] : [];             // what the backend said of it
  const answer = panel.mode === "diff"                               // changed: its lines against HEAD
    ? await sendCommand("file-diff", { session, path: panel.path })  // `FileDiffState`
    : await sendCommand("file", { session, path: panel.path });      // `FileTextState`
  if (mine !== asking) return;                                       // another file or state since: dropped
  const lines = div("file-lines");                                   // the lines' block
  if (panel.mode === "diff") fillLines(lines, answer, "");           // a diff's lines, no lead in the pane
  else fillText(lines, answer);                                      // the text, syntax-coloured
  body.replaceChildren(...notes, lines);                             // replaced whole
}

/**
 * A `Problem` of the panel: its message said, its raw text on hover.
 * @param {{kind: string, message: string, raw: string|null}} note what could not be read
 * @returns {HTMLElement} the line
 */
function problem(note) {
  const el = div("problem", note.message);                           // yellow, as written
  if (note.raw) el.title = note.raw;                                 // the raw output, on hover
  return el;                                                         // placed by the caller
}

/**
 * Draw a `file` answer into `el`: each line numbered in a dim gutter, its pieces in their syntax colours; the note
 * instead of lines, the cut, or the error.
 * @param {HTMLElement} el where the lines go
 * @param {{ok: boolean, result?: object, error?: string}} answer the table's answer
 */
function fillText(el, answer) {
  if (!answer.ok) { el.replaceChildren(div("problem", answer.error)); return; }  // a failure (or «not built»), said
  const result = answer.result;                                      // `FileTextState`
  const parts = result.lines.map((pieces, i) => {                    // one line each
    const line = div("dline");                                       // 19 px, as written
    line.append(span("gutter", `${String(i + 1).padStart(3)}   `));  // its number, dim
    for (const [cls, text] of pieces) line.append(SYNTAX.has(cls) ? span(`syn-${cls}`, text) : text);  // coloured
    return line;                                                     // placed below
  });
  if (result.note) parts.push(div("diff-note", result.note));        // a file that is not text, named
  if (result.cut) parts.push(div("diff-more", "… more lines"));      // cut by the backend's cap
  el.replaceChildren(...parts);                                      // replaced whole
}
