// The window's frame and fullscreen, as the host window tells them (`js/shell_bridge`: `windowState` asked once,
// `onWindow` at every change), written on the root element for the sheets (topbar.css): `data-frame` is `own` (the app
// draws its own top: the bar is the window's handle and leaves the desktop's controls their room) or `system` (the
// desktop's title bar), and `data-fullscreen` is there while the window fills the screen. In a plain tab, or beside a
// shell without these calls, neither is written. A change heard from `onWindow` wins over the first answer, which may
// come later. The bar (`js/topbar`) is told of each state (its room moves with fullscreen). The page never asks for
// fullscreen: it is the window's key, F11. Nothing is sent to the backend.
import * as bridge from "./shell_bridge.js";                         // the host window's calls

let tell = () => {};                                                 // the bar's listener
let heard = false;                                                   // a change came: the first answer is older

/**
 * Listen to the window and ask its state once; `onChange` is told each state written.
 * @param {function({frame: string, fullscreen: boolean}): void} onChange the bar's redraw
 */
export function mount(onChange) {
  tell = onChange;                                                   // told at each state
  bridge.onWindow((state) => { heard = true; apply(state); });       // every change, from now on
  bridge.windowState().then((state) => { if (state && !heard) apply(state); });  // the state now, unless overtaken
}

/**
 * Write a state on the root element and tell the bar.
 * @param {{frame: string, fullscreen: boolean}} state as the shell said it
 */
function apply(state) {
  const root = document.documentElement;                             // read by the sheets
  if (root.dataset.frame !== state.frame) root.dataset.frame = state.frame;  // `own` or `system`
  root.toggleAttribute("data-fullscreen", state.fullscreen);         // while the window fills the screen
  tell(state);                                                       // the bar's room
}
