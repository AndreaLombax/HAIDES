// The one line over the session in `#tabs` (chosen on pictures; there is no top line's region), left to right:
// Lucide's `panel-left-open` while the bar is not shown on this page (it brings the bar back), the tab row (`#tab-row`: the Session tab,
// whose word is the selected session's name, `Diff +n,-n` (`Diff` alone once those sums were seen on it, the row's
// `counts_seen`) and `Shell`, each a click that sends `tab`; a click on
// «Shell» also starts the tab's shell and asks the focus into it, `js/shell_tab`; the pane's `data-tab` says which is
// shown) or, while a panel takes the centre, the
// panel's title in its place (`#pane-title`, written by the panel), the spacer (room), the marks of who is acting
// (`#marks`, `js/marks`) and the one control (`#controls`, `js/layout`). An installed layer's module puts its own nodes
// right after the spacer. With no session selected the line holds no words: the pane's card says it. While a view runs
// in the pane (`js/pane_views`: Claude Code's agent view, its login) the Session tab's word is the view's name, and it
// is the only tab when nothing is selected. Too narrow a line cuts the session's name with `…`, the Diff and Shell tabs
// last.
import * as panels from "./panels.js";                              // `tab`, closing an open panel first
import { wingArrow } from "./layout.js";                             // the bar's arrow
import { counts, icon, span } from "./look.js";                      // the look's small builders
import { ask } from "./shell_tab.js";                                // the focus into the tab's shell, once drawn
import { viewName, viewOf } from "./pane_views.js";                 // a view's name in the Session tab's place
import { changed } from "./same.js";                                 // what was drawn last

let tabs = null;                                                     // `#tab-row`
let show = null;                                                     // the bar's way back, at the line's left end

/**
 * Build this module's part of the line inside its region, once: the bar's way back first, then the spacer.
 * @param {HTMLElement} el the region of index.html named in this file's first line (`#tabs`)
 */
export function mount(el) {
  tabs = document.getElementById("tab-row");                         // the tab row of the line
  show = wingArrow("bar", true, icon("panel-left-open"), "Show the left bar");  // the bar back, here too (narrow)
  el.prepend(show);                                                  // at the line's left end
  el.insertBefore(span("spacer"), document.getElementById("marks"));  // pushes the rest to the right
  const bar = document.getElementById("bar");                        // the bar, shown or hidden by `js/layout`
  new MutationObserver(drawArrow).observe(bar, { attributes: true, attributeFilter: ["hidden"] });  // on this page
  drawArrow();                                                       // as the page starts
}

/**
 * Draw the pushed state; called at every push. Nothing is decided here.
 * @param {object} state `model/state.State`
 */
export function render(state) {
  drawArrow();                                                       // the bar as this page shows it now
  const row = state.rows.find((r) => r.key === state.view.selected); // the selected row, as pushed (the follow rule)
  const view = viewName(viewOf(state));                              // a view in the pane: its name, or null
  const name = view || (row ? (row.name || row.folder) : null);      // the view's name, or the row's title, or none
  const sums = row && !row.counts_seen ? row.counts : null;          // seen on its Diff tab: none drawn
  if (!changed("topline.tabs", { name, tab: state.view.tab, counts: sums, row: Boolean(row) })) return;  // as drawn
  document.getElementById("pane").dataset.tab = state.view.tab;      // the Diff tab's rules key on it
  if (!row && !view) return void tabs.replaceChildren();             // no session, no view: no tab, no word
  const session = tab("session", name, state.view.tab);              // the session's name (or the view's) is its tab
  if (!row) return void tabs.replaceChildren(session);                // a view over no row: its name alone
  const diff = tab("diff", "Diff", state.view.tab);                  // the session's changes
  if (sums) diff.firstChild.append(" ", counts(sums));               // the first group's sums, coloured
  tabs.replaceChildren(session, diff, tab("shell", "Shell", state.view.tab));  // the three tabs, the Shell's no count
}

/**
 * The bar's way back while the bar is not shown on this page (hidden by the view or by the narrow rule), nothing
 * otherwise.
 */
function drawArrow() {
  const hidden = document.getElementById("bar").hidden;              // as `js/layout` left it
  if (show.hidden !== !hidden) show.hidden = !hidden;                // drawn only while the bar is hidden
}

/**
 * One tab: its word, shown or not, and a click that sends `tab`; «Shell» answered ok asks the focus into its shell.
 * @param {string} name `session`, `diff` or `shell`
 * @param {string} text what it says
 * @param {string} shown the tab shown now
 * @returns {HTMLElement} the tab
 */
function tab(name, text, shown) {
  const el = span(`tab tab-${name}${name === shown ? " shown" : ""}`);  // the shown one is lit
  el.append(span("tab-text", text));                                 // its words, cut with … when narrow
  el.addEventListener("click", () => panels.tab({ tab: name }).then((answer) => {  // the shared view changes
    if (answer.ok && name === "shell") ask();                        // its shell started: the keys into it
  }));
  return el;                                                         // placed by the caller
}
