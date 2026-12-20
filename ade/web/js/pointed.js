// The highlighted file (`o` opens the highlighted file): the file line the pointer
// rests on, in the Files tree or the Diff tab. A line holds itself here while the pointer is on it; nothing else
// is kept, and nothing is decided: `js/keys` sends `open-file` with the path, and the backend opens it.
let path = null;                                                     // the path in the checkout, or null

/**
 * Make `el` the highlighted file while the pointer rests on it.
 * @param {HTMLElement} el a file's line
 * @param {string} file its path in the checkout (what `open-file` takes)
 */
export function hold(el, file) {
  el.addEventListener("mouseenter", () => { path = file; });         // the pointer came onto it
  el.addEventListener("mouseleave", () => { if (path === file) path = null; });  // and left it
}

/**
 * The highlighted file, or null.
 * @returns {string|null} its path in the checkout
 */
export function pointed() {
  return path;                                                       // as last held
}
