// How a link on a terminal opens: only a click that carries Shift, through the backend (`open-link`), which checks the
// one string and lets only http and https addresses leave the app (anything else is refused there, said on the key
// menu's line). The screen's addresses (`js/links`) and a terminal's own links (OSC 8: a program makes a word a link)
// follow this one rule. `linkHandler` is the one handler every terminal widget is given (the session's, `js/terminal`;
// the shells', `js/shell_widget`) in place of the library's own, which asks `confirm` and then opens a window: a
// plain click on such a link does nothing and asks nothing. The library hands it only http and https links
// (`allowNonHttpProtocols` is never set). A screen whose own Shift+click listener opens the text under the pointer
// says so with `opensOwn`, so that one click opens once.
import { sendCommand } from "./api.js";                              // the one way out
import { say } from "./keymenu.js";                                  // the page's message line

const owners = [];                                                   // screens that open their own text on Shift+click

/**
 * Open a clicked link when the click carries Shift: send `open-link` with it and say the answer; otherwise nothing.
 * @param {MouseEvent} event the click (or the release the widget took as one)
 * @param {string} text the address, or the screen's candidate as it stands
 */
export function activate(event, text) {
  if (!event.shiftKey) return;                                       // a plain click is never a link here
  sendCommand("open-link", { text }).then((answer) => {              // checked and opened by the backend
    const problem = answer.ok ? answer.result.problem : null;        // a browser that could not be started
    if (!answer.ok) say(answer.error);                               // refused, with why
    else say(problem ? problem.message : "");                        // said, or the line cleared
  });
}

/**
 * A screen opens the text under the pointer itself on Shift+click: `test(event)` is true when it does for that event.
 * @param {function(MouseEvent): boolean} test whether the screen's own listener opens something for this click
 */
export function opensOwn(test) {
  owners.push(test);                                                 // asked at each activation
}

/** The widgets' link handler: a terminal's own link opens as `activate` says, unless its screen opens it already. */
export const linkHandler = {
  activate: (event, uri) => {                                        // the library's call: event, address, range
    if (!owners.some((own) => own(event))) activate(event, uri);     // one click, one open
  },
};
