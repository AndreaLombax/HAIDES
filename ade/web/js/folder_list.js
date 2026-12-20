// The list under «another folder» (split from `js/folder_complete`): its rows, the highlighted one, a
// press on a name, and the walk's drawing. It opens only when Tab's answer says so (`FolderMatchState.opens`) and holds
// that answer's rows as they came: names under `typed_directory`, or whole paths. It lies over what is under the
// field: the panel's element for it takes no height and its box hangs from it, framed. Nothing is decided
// here: the rows, their order and what a press writes are the backend's answer.
import { makeList } from "./scroll.js";                              // no native scroll bar, `… n more`

/**
 * The list's elements on the field's state `s`: `s.list` (the panel's element, no height), its box and the rows'
 * region, a press on a name handed to `onName`.
 * @param {object} s the field's state (`js/folder_complete`)
 * @param {function(string): void} onName a press on a row: its name, as listed
 * @returns {HTMLElement} the panel's element for the list
 */
export function build(s, onName) {
  const names = div("folder-names");                                 // at most eight rows high (panel.css)
  const hung = div("folder-list-box");                               // its own box, over what is under the field
  hung.append(names);                                                // the rows
  s.list = div("folder-list");                                       // the panel's element for it: no height
  s.list.append(hung);                                               // the box hangs from it (panel.css)
  s.list.hidden = true;                                              // closed until Tab opens it
  s.rows = makeList(names);                                          // scrolls by wheel, says `… n more`
  s.kept = new Map();                                                // a row kept per name, patched in place
  s.listed = null;                                                   // the answer whose rows are listed
  s.at = -1;                                                         // no row highlighted
  s.list.addEventListener("mousedown", (event) => event.preventDefault());  // a click keeps the field's focus
  pressByName(s, names, onName);                                     // a press on a name, by its name
  return s.list;                                                     // placed by the panel
}

/**
 * Open the list on an answer's rows (Tab said so), nothing highlighted.
 * @param {object} s the field's state
 * @param {object} r `FolderMatchState`
 */
export function open(s, r) {
  s.listed = r;                                                      // its rows
  s.at = -1;                                                         // nothing highlighted yet
  draw(s);                                                           // shown
}

/**
 * Whether the list is open.
 * @param {object} s the field's state
 * @returns {boolean} open
 */
export function isOpen(s) {
  return s.listed !== null;                                          // an answer listed
}

/**
 * Close the list; a walk ends where it is.
 * @param {object} s the field's state
 */
export function close(s) {
  s.listed = null;                                                   // nothing listed
  s.at = -1;                                                         // nothing highlighted
  s.walk = null;                                                     // no walk
  s.list.hidden = true;                                              // gone
}

/**
 * Draw the listed rows (the highlighted one inverse) and the count the cap left out.
 * @param {object} s the field's state
 */
export function draw(s) {
  const r = s.listed;                                                // the answer listed
  if (!r) return;                                                    // closed
  const rows = r.names.map((name, i) => nameRow(s, name, i === s.at));  // one per row, kept by name
  if (r.more) rows.push(nameRow(s, `… ${r.more} more not listed`, false, true));  // the cap, said
  s.rows.setRows(rows);                                              // placed: only what came, went or moved
  for (const key of [...s.kept.keys()]) if (!s.kept.get(key).isConnected) s.kept.delete(key);  // gone
  s.list.hidden = false;                                             // open
  if (s.at >= 0) s.rows.reveal(s.at);                                // the highlighted row in view
}

/**
 * Move the highlight; above the first row, none is highlighted.
 * @param {object} s the field's state
 * @param {number} delta +1 down, -1 up
 */
export function move(s, delta) {
  const n = s.listed ? s.listed.names.length : 0;                    // the rows listed
  s.at = Math.max(-1, Math.min(n - 1, s.at + delta));                // within the list
  draw(s);                                                           // redrawn, the highlight in view
}

/**
 * One row of the list, the one kept for that name patched in place (a press on it survives a push).
 * @param {object} s the field's state
 * @param {string} name the row's name or path, or the cap's words
 * @param {boolean} on highlighted
 * @param {boolean} [cut] the cap's words, not a row
 * @returns {HTMLElement} the row
 */
function nameRow(s, name, on, cut = false) {
  const key = cut ? "\0more" : name;                                 // the cap's line has a key of its own
  let row = s.kept.get(key);                                         // kept since the last draw
  if (!row) { row = div("folder-name"); s.kept.set(key, row); }      // a new row
  if (!cut) row.dataset.name = name;                                 // read by the list's listener
  const cls = `folder-name${on ? " on" : ""}${cut ? " cut" : ""}`;   // inverse while highlighted
  if (row.className !== cls) row.className = cls;                    // when it changed
  if (row.textContent !== name) row.textContent = name;              // never HTML
  return row;                                                        // placed by the list
}

/**
 * A press on a row: the row under the pointer at the press and at its release, the same one.
 * @param {object} s the field's state
 * @param {HTMLElement} names the rows' region
 * @param {function(string): void} onName what a press does with the row's name
 */
function pressByName(s, names, onName) {
  const nameAt = (ev) => {                                           // the row's name under the pointer, or null
    const hit = ev.button === 0 ? document.elementFromPoint(ev.clientX, ev.clientY) : null;  // a left press only
    const row = hit && hit.closest(".folder-name:not(.cut)");        // a row
    return row && names.contains(row) ? row.dataset.name : null;     // by name, whatever was redrawn
  };
  names.addEventListener("pointerdown", (ev) => { s.pressed = nameAt(ev); });  // at the press
  names.addEventListener("pointerup", (ev) => {                      // at the release
    const name = nameAt(ev);                                         // the same row: a press
    if (name !== null && name === s.pressed && s.listed) onName(name);  // handed on
    s.pressed = null;                                                // used
  });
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
