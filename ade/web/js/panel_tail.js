// The new-session panel's tail: the sections under its start, in their order, the chosen folder's past conversations
// (`js/panel_resume`), the sessions that run elsewhere (`js/panel_elsewhere`), then the row that opens Claude Code's
// agent view (`js/panel_agents`), always drawn, the panel's last stop. This module mounts them, keeps their order and
// passes the keys between them: ↓ from the prompt enters the first section drawn, ↓ from a section's last row the next
// one drawn, ↑ from a section's first row the last row of the one drawn above it, else the prompt. Each section draws
// what the backend answered; nothing is decided here.
import * as agents from "./panel_agents.js";                         // Claude Code's agent view, the last stop
import * as elsewhere from "./panel_elsewhere.js";                 // sessions outside the app
import * as resume from "./panel_resume.js";                         // the chosen folder's past conversations

/**
 * Mount the tail for a panel just opened.
 * @param {{prompt: function(): void, close: function(): void, said: function(string): void,
 *   send: function(function(string): void): void}} hooks give the prompt the keys; close the panel; say a line in the
 *   panel's words; send the agent view's press (its words said through the function given)
 * @returns {{box: HTMLElement, after: HTMLElement[]}} the block placed in the panel's column under its start, and the
 *   sections placed under the column, in their order
 */
export function mount(hooks) {
  const box = resume.mount({ back: hooks.prompt, next: () => elsewhere.enter() || agents.enter(),  // under start
    close: hooks.close, said: hooks.said });                         // its refusals in the panel's line
  const after = [elsewhere.mount({ back: () => resume.enter(true) || hooks.prompt(), next: () => agents.enter(),
    close: hooks.close }),                                           // the sessions elsewhere
  agents.mount({ send: hooks.send, back: () => elsewhere.enterLast() || resume.enter(true) || hooks.prompt(),
    close: hooks.close })];                                          // the last stop
  return { box, after };                                             // placed by `js/panel_new`
}

/**
 * The folder chosen now, handed to the past conversations (a row's path, or the field's answer).
 * @param {string|null} folder the folder, absolute; null: none
 */
export function show(folder) {
  resume.show(folder);                                               // its conversations, asked once settled
}

/**
 * Give the tail the keys from above (↓ from the prompt): the first section drawn, from the top; the agent view's row
 * when no other is drawn.
 * @returns {boolean} true: the last row is always drawn
 */
export function enter() {
  return resume.enter() || elsewhere.enter() || agents.enter();      // in their order
}
