// What the page drew last, by name. Nine to eleven pushes follow one
// click; a module that rebuilt its part at each of them took the element under a pressed pointer out of the page,
// and the press was lost. Each module's `render` asks `changed` with the parts it draws and returns at once when they
// are the same as last drawn; `place` puts a list's children in order without taking a kept one out of the page.

const drawn = new Map();                                             // name → the JSON text last drawn under it
const drawnIn = new WeakMap();                                       // element → the JSON text last drawn in it

/**
 * Whether `value` differs from the one last drawn under `name` (by its JSON text); when it does, it is kept as the
 * one drawn from now on. The first call under a name always differs.
 * @param {string} name the part's name, unique in the page (`sessions.rows`, `strip`…)
 * @param {*} value every input the part is drawn from (plain JSON)
 * @returns {boolean} true: draw it; false: it is drawn already
 */
export function changed(name, value) {
  const text = JSON.stringify(value);                                // its text
  if (drawn.get(name) === text) return false;                        // the same as drawn
  drawn.set(name, text);                                             // drawn from now on
  return true;                                                       // to draw
}

/**
 * Whether `value` differs from the one last drawn in the element `el` (by its JSON text): a part another module may
 * build anew (the top line's places an installed layer fills) is drawn again in a new element even with the same value.
 * @param {Element} el the element drawn into
 * @param {*} value every input drawn there (plain JSON)
 * @returns {boolean} true: draw it; false: it is drawn already
 */
export function changedIn(el, value) {
  const text = JSON.stringify(value);                                // its text
  if (drawnIn.get(el) === text) return false;                       // the same, in the same element
  drawnIn.set(el, text);                                             // drawn from now on
  return true;                                                       // to draw
}

/**
 * Make `children` the element children of `parent`, in order: a kept child is moved only when it is out of place, a
 * child not kept is removed, a new one inserted. Nothing moves when the order is already right.
 * @param {HTMLElement} parent the list's element
 * @param {HTMLElement[]} children the elements it holds from now on
 * @returns {boolean} whether anything was inserted, moved or removed
 */
export function place(parent, children) {
  const keep = new Set(children);                                    // the elements that stay or come
  let moved = false;                                                 // nothing yet
  for (const old of [...parent.children]) {                          // the elements there now
    if (!keep.has(old)) { old.remove(); moved = true; }              // gone from the list
  }
  children.forEach((child, i) => {                                   // in the new order
    if (parent.children[i] === child) return;                        // in place already
    parent.insertBefore(child, parent.children[i] || null);          // moved, or inserted
    moved = true;                                                    // something changed
  });
  return moved;                                                      // for a layout that follows the rows
}
