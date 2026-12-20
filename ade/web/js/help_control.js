// The help control, for whoever does not know the window yet: a `?` drawn in a ring, in a 24 px box, that opens the
// help panel as the key `?` does (`ade:panel` with `help`, routed by `js/main`). Two stand in the window, built here
// alike: at the right end of the line over the session, before the fold control (`js/layout`), and in the top bar's
// right group while the session is alone, before the way back (`js/topbar`), so that help stays one press away while
// the key menu is hidden.
// A press on it never takes the focus, so that the panel's Esc gives the keys back where they were, as after the key
// `?`. It has no key of its own.
import { control, icon } from "./look.js";                           // the small control and its icon

const WORDS = "Help: what each part does";                           // its title and accessible name

/**
 * A new help control (each place builds its own).
 * @returns {HTMLElement} the control, placed by the caller
 */
export function helpControl() {
  const el = control(icon("circle-question-mark"), WORDS, () => document.dispatchEvent(new CustomEvent("ade:panel", {
    detail: "help" })));                                             // the help panel, as `?` opens it
  el.classList.add("help-ctl");                                      // named for the sheets and the checks
  el.addEventListener("mousedown", (event) => event.preventDefault());  // a press never takes the focus
  return el;                                                         // placed by the caller
}
