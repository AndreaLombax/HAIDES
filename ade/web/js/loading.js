// The sign a panel draws while its first read for the selected session is under way (`state.panels.pending`, the
// backend's names `files`, `diff`, `artifacts`): the pane card's spinner glyphs and the word «Loading…», dim, in the
// panel's own size; laid out at once and painted 300 ms after it enters the page (loading.css), so that a read that
// ends sooner never flashes it. Used by js/files, js/artifacts and js/diff; it imports nothing.

/**
 * Whether the panel `name` waits for its first read: a session is selected and the backend names the panel in
 * `panels.pending` (no selection, no sign, whatever the names say).
 * @param {object} state `model/state.State`
 * @param {string} name `files`, `diff` or `artifacts`
 * @returns {boolean} true: draw the sign
 */
export function waiting(state, name) {
  return !!state.view.selected && (state.panels.pending || []).includes(name);  // named, for a selected session
}

/**
 * A new sign: `div.loading[role=status]` holding the word (its glyph is the sheet's `::before`). A module keeps one
 * and puts the same element back, so that its 300 ms are counted once.
 * @returns {HTMLElement} the sign
 */
export function sign() {
  const el = document.createElement("div");                         // one line
  el.className = "loading";                                          // loading.css: dim, the glyph, the delay
  el.setAttribute("role", "status");                                 // read out as a status
  el.textContent = "Loading…";                                       // the word
  return el;                                                         // kept by its module
}

/**
 * Make `sign` the only child of `el`, unless it is already (taken out and put back, it would wait 300 ms again).
 * @param {HTMLElement} el the panel's body or note
 * @param {HTMLElement} sign the module's sign
 */
export function hold(el, sign) {
  if (el.childNodes.length === 1 && el.firstChild === sign) return;  // in place: its delay goes on
  el.replaceChildren(sign);                                          // alone in it
}
