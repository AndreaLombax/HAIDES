// The two marks of `#marks` that are never folded away: the keys switch with the time it ends,
// and the notice of the last outside command with its caller, both from `state.driving`.
// Each mark is a dim word and a filled box, as the top line's marks («Top line»): `keys` with
// `on until hh:mm`, `outside` with the command's name and `from <caller>`. Silent when there is nothing to say: the
// region is left empty and `centre.css` takes it out of the tab row. The backend decides both; the page draws them.
import { span } from "./look.js";                                    // the look's small builders
import { changed } from "./same.js";                                 // what was drawn last

let region = null;                                                   // `#marks`

/**
 * Build this module's part of the page inside its region, once.
 * @param {HTMLElement} el the region of index.html named in this file's first line
 */
export function mount(el) {
  region = el;                                                       // drawn into at every push
}

/**
 * Draw the pushed state; called at every push. Nothing is decided here.
 * @param {object} state `model/state.State`
 */
export function render(state) {
  const driving = state.driving;                                     // who is driving, as the backend judged it
  if (!changed("marks", driving)) return;                            // the same marks as drawn
  const marks = [];                                                  // left to right
  if (driving.keys_on) marks.push(keysMark(driving.keys_until));     // the switch, while it is on
  if (driving.outside) marks.push(outsideMark(driving.outside));     // the last outside command, until a press
  region.replaceChildren(...marks);                                  // nothing at all when both are silent
}

/**
 * The keys switch: `remote typing` and a box `on until hh:mm` (the words say what it does).
 * @param {number|null} until the switch's end, wall-clock seconds
 * @returns {HTMLElement} the mark
 */
function keysMark(until) {
  const mark = span("mark mark-keys", "remote typing ");             // the words, dim
  mark.title = "Other sessions may type into this session until then; switched off in the settings";  // its hint
  mark.append(span("mark-box", until === null ? "on" : `on until ${clock(until)}`));  // when it ends
  return mark;                                                       // placed by render
}

/**
 * The notice of the last outside command: `outside`, a box with the command's name, `from <caller>`.
 * @param {{command: string, caller: string, at: number}} outside the notice as pushed
 * @returns {HTMLElement} the mark
 */
function outsideMark(outside) {
  const mark = span("mark mark-outside", "outside ");                // the word, dim
  mark.title = `${outside.command} from ${outside.caller} at ${clock(outside.at)}; shown until you press a key or click`;
  mark.append(span("mark-box", outside.command), " ", span("mark-caller", `from ${outside.caller}`));  // what, who
  return mark;                                                       // placed by render
}

/**
 * Wall-clock seconds as `hh:mm` in the page's own time zone.
 * @param {number} seconds since the epoch
 * @returns {string} the hour and minute
 */
function clock(seconds) {
  const at = new Date(seconds * 1000);                               // the instant
  const two = (n) => String(n).padStart(2, "0");                     // two digits
  return `${two(at.getHours())}:${two(at.getMinutes())}`;            // as the top line writes `on until hh:mm`
}
