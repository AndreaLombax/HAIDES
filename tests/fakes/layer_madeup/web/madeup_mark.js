// A made-up layer's page module (the public suite's, never shipped): ONE mark in the line over the session, right
// after its spacer, saying the selected row's `layer.mark` as the state pushes it (nothing when the row has none).
// It imports the page's own store by its frozen name (`../js/store.js`, the same module the page holds), and links
// its sheet from its own folder, `layer/`, beside it.
import { subscribe } from "../js/store.js";                          // the page's one store

const SHEET = new URL("./madeup_mark.css", import.meta.url);         // beside this module, under `layer/`
let mark = null;                                                     // the one node

/**
 * Link the sheet, put the mark right after the spacer, and draw each pushed state.
 */
export function mount() {
  const link = document.createElement("link");                       // the sheet
  link.rel = "stylesheet";                                           // applied
  link.href = SHEET.href;                                            // `…/layer/madeup_mark.css`
  document.head.append(link);                                        // last
  mark = document.createElement("span");                             // the mark
  mark.className = "madeup-mark";                                    // its sheet's
  document.querySelector("#tabs > .spacer").after(mark);             // right after the spacer, never before #marks
  subscribe(draw);                                                   // now and at every push
}

/**
 * The selected row's `layer.mark`, or nothing.
 * @param {object} state `model/state.State`
 */
function draw(state) {
  const row = state.rows.find((r) => r.key === state.view.selected); // the selected row, as pushed
  const text = row && row.layer && typeof row.layer.mark === "string" ? row.layer.mark : "";  // its mark, if any
  if (mark.textContent !== text) mark.textContent = text;            // written only when it differs
}
