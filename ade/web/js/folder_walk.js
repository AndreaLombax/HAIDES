// Tab's walk through the listed rows (on the list Tab opened), as the person's
// shell walks its menu under the line: with the list open, each Tab writes the next row in the field and highlights
// it, Shift+Tab the previous, and ↓ ↑ do the same while it lasts, around the list's ends; Esc gives back what was typed
// before it. A typed key goes on from what the field holds (`js/folder_complete` closes the list then). The rows, their
// order and what precedes them are the backend's answer (`folders`); nothing is decided here.

/**
 * One step of the walk; the first one remembers what was typed. The row reached is written after the directory as
 * typed (`typed_directory`: `~/…` stays under `~`; empty for whole paths), with no `/` after it, so that a typed
 * `/` goes into it.
 * @param {object} s the field's state (`js/folder_complete`): the answer listed, its highlight `at`, its field
 * @param {number} delta +1 the next row, -1 the previous
 * @param {function(object, string): void} write puts a text in the field without taking it for typing
 */
export function step(s, delta, write) {
  const r = s.listed;                                                // the answer the list holds
  if (!s.walk) s.walk = { typed: s.field.value };                    // begun: what to give back
  const n = r.names.length;                                          // the rows listed
  s.at = s.at < 0 ? (delta > 0 ? 0 : n - 1) : (s.at + delta + n) % n;  // the next one, around the ends
  write(s, `${r.typed_directory}${r.names[s.at]}`);                  // its path, in the form typed
}

/**
 * End the walk and give back what was typed before it.
 * @param {object} s the field's state
 * @param {function(object, string): void} write puts a text in the field without taking it for typing
 */
export function back(s, write) {
  const typed = s.walk.typed;                                        // as the person left it
  s.walk = null;                                                     // over
  s.at = -1;                                                         // nothing highlighted
  write(s, typed);                                                   // given back
}
