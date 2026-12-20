// The Artifacts section in `#artifacts`: one line per entry of `state.panels.artifacts`; a click opens
// the link in the browser, and the page fetches nothing.
// The page sends the link through `open-link`: the backend checks it and hands it to the browser, and says a
// browser that could not be started. At most four lines show (96 px), then `… n more`; a click on the label
// collapses the section. With no session selected the section takes no room. The row last clicked draws as a selected
// session's row does (`open-row`, files.css) until another row is clicked or the selected session changes: the page's
// own state, nothing sent or kept. While the selected session's pages are being read (`artifacts` in
// `panels.pending`) and none is listed yet, the head's note is the sign (`js/loading`), never «none in this session».
import { sendCommand } from "./api.js";                              // the one way out
import * as loading from "./loading.js";                             // the sign while the pages are read
import { icon, span } from "./look.js";                              // the look's small builders
import { changed } from "./same.js";                                 // what was drawn last
import { makeNativeList } from "./scroll_native.js";               // scrolled by the browser, no thumb drawn

const parts = { region: null, head: null, note: null, problem: null, box: null, list: null, sign: null };  // built once
let current = null;                                                  // the last state drawn
let said = "";                                                       // what the last open answered, until the next
let picked = null;                                                   // the page last clicked (its url), or null
let pickedFor = null;                                                // the selected session it was clicked for

/**
 * Build this module's part of the page inside its region, once.
 * @param {HTMLElement} el the region of index.html named in this file's first line
 */
export function mount(el) {
  parts.region = el;                                                 // `#artifacts`
  parts.head = document.createElement("div");                        // the label and the count
  parts.head.className = "section-head";                             // the shared head line
  buildHead();                                                       // its label and its count, once
  parts.problem = span("problem");                                   // a browser that failed, yellow
  parts.box = document.createElement("div");                         // the list's place
  parts.box.className = "pages";                                     // 8 px under the head, four lines at most
  el.append(parts.head, parts.problem, parts.box);                   // in the region
  parts.list = makeNativeList(parts.box);                            // scrolled by the browser, says `… n more`
  parts.sign = loading.sign();                                       // one sign, put back while the pages are read
  el.hidden = true;                                                  // nothing until a session is selected
}

/**
 * Draw the pushed state; called at every push. Nothing is decided here.
 * @param {object} state `model/state.State`
 */
export function render(state) {
  current = state;                                                   // kept for a redraw
  if (state.view.selected !== pickedFor) { picked = null; pickedFor = state.view.selected; }  // another session
  const signed = !state.panels.artifacts.length && loading.waiting(state, "artifacts");  // none yet, read under way
  if (!changed("artifacts", { selected: Boolean(state.view.selected), pages: state.panels.artifacts, said,
    collapsed: state.view.collapsed, picked, signed })) return;      // every input it draws: the same
  parts.region.hidden = !state.view.selected;                        // no session: the section takes no room
  if (!state.view.selected) return;                                  // nothing to say
  const pages = state.panels.artifacts;                              // as pushed
  const collapsed = state.view.collapsed.includes("artifacts");      // the label folded it
  const alone = ["sessions", "files"].every((s) => state.view.collapsed.includes(s));  // the others folded
  parts.region.classList.toggle("alone", alone);                     // then it takes the height it needs
  if (signed) loading.hold(parts.note, parts.sign);                  // read under way: the sign, kept in place
  else parts.note.textContent = pages.length ? `${pages.length} · this session` : "none in this session";  // in place
  parts.problem.textContent = said;                                  // empty: takes no room
  parts.box.hidden = collapsed || !pages.length;                     // nothing to list, or folded
  parts.list.setRows(pages.map(line));                               // one line per page
}

/**
 * Build the head's label and count once (a push between a press and its release used to replace the label, and the
 * click was lost, as on the Files head): the label folds or unfolds the section as the state says at the click.
 */
function buildHead() {
  const label = span("label label-artifacts", "Artifacts");          // the dim box
  label.addEventListener("click", () => collapse(!(current && current.view.collapsed.includes("artifacts"))));  // the other way
  parts.note = span("dim");                                          // `n · this session`, set at each push
  parts.head.append(label, parts.note);                              // left to right, for good
}

/**
 * One page: its icon (Lucide's `app-window`), its title, its way out (`arrow-up-right`). A click opens it in the
 * browser through `open-link`.
 * @param {object} page `model/state.ArtifactState`
 * @returns {HTMLElement} the line
 */
function line(page) {
  const el = document.createElement("div");                          // one line
  el.className = "page";                                             // 24 px, gap 8
  el.title = `Opens the page in your browser: ${page.url}`;          // what a click does, and where
  el.dataset.url = page.url;                                         // read by the browser harness
  if (page.url === picked) el.classList.add("open-row");             // the page last clicked
  const go = span("go");                                             // the way out, dim
  go.append(icon("arrow-up-right"));                                 // Lucide's arrow
  el.append(icon("app-window"), span("title", page.title), go);      // left to right
  el.addEventListener("click", () => open(page.url));                // the browser, never a fetch
  return el;                                                         // placed by the list
}

/**
 * Ask the backend to open a page's link; what it could not open is said under the head. The row clicked is drawn as
 * the selected one at once.
 * @param {string} url the page's link, as pushed
 */
async function open(url) {
  picked = url;                                                      // this row, from now on
  if (current) render(current);                                      // drawn now
  const answer = await sendCommand("open-link", { text: url });      // checked and opened by the backend
  const problem = answer.ok ? answer.result.problem : null;          // a browser that could not be started
  said = answer.ok ? (problem ? problem.message : "") : answer.error;  // the backend's words
  if (current) render(current);                                      // drawn now
}

/**
 * Fold or unfold the section.
 * @param {boolean} collapsed the new state
 */
async function collapse(collapsed) {
  const answer = await sendCommand("collapse", { section: "artifacts", collapsed });  // the shared view
  said = answer.ok ? "" : answer.error;                              // a refusal is said
  if (current) render(current);                                      // drawn now
}
