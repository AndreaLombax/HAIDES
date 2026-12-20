// The browser's own menu at a right press (the person's remark: «i can right click in the app via chrome and see the
// web page right click menu»). The desktop window builds no menu of its own; in a browser this module keeps the
// browser's menu from opening anywhere in the page but over an editable field, where its cut, copy and paste are the
// field's. Over the terminal and the shell a right press pastes (`js/clipboard`); in the diff and the file pane a
// selection is copied with Ctrl+C.
const EDITABLE = "input, textarea, [contenteditable]:not([contenteditable='false'])";  // where the menu stays

/**
 * Keep the browser's menu from the page, once.
 */
export function mount() {
  document.addEventListener("contextmenu", (ev) => {                 // a right press, or the menu key
    if (!editable(ev.target)) ev.preventDefault();                   // anywhere but a field: no menu
  });
}

/**
 * True when the menu was asked for over an editable field.
 * @param {EventTarget} target where it was asked
 * @returns {boolean} an input, a text area or an editable element, or inside one
 */
function editable(target) {
  return target instanceof Element && Boolean(target.closest(EDITABLE));  // the field, or a part of it
}
