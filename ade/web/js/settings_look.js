// The settings panel's Look group (a part of `js/panel_settings`): `Theme`, one row with the chosen palette's name
// and its six swatches, that opens under it, in place, the palettes' list (each palette with its swatches on its own
// ground) and the note that sessions keep the kind they started with; `Font`, one row with the chosen family, that
// opens the families' list (each drawn in itself) or, with no list, a field that takes any family, and its note once
// the terminal's family is known; `Text size` and `Zoom`. A choice applies at once and its list stays open; a second
// press closes it; both are closed at every opening of the panel. It builds its rows once per opening and draws them
// from the values and the answers the panel hands in; every change goes out through the panel's `send`. It decides
// nothing and imports nothing from the panel.
import { refused } from "./keymenu.js";                              // a refusal's words, the command named once
import { button, div, field, fold, foldEnd, row, said } from "./settings_builders.js";  // the panel's small builders
import { span } from "./look.js";                                    // the look's small builders
import { makeList } from "./scroll.js";                              // lists without a native scroll bar

let parts = null;                                                    // this opening's elements
let send = null;                                                     // the panel's one way out
let opened = { theme: false, font: false };                          // the rows pressed open since the panel opened

/**
 * The group's rows, built once per opening of the panel, `Theme` and `Font` closed.
 * @param {function(string, object): void} sendTo the panel's `send` (a refusal said on its line)
 * @param {function(): object} values the pushed values now (`state.settings.values`)
 * @param {function(): void} redraw the panel's draw, after a press on `Theme` or `Font`
 * @param {string|null} kindAtOpen the palette's kind when the panel opened (dark or light)
 * @returns {HTMLElement[]} the group's elements, top to bottom
 */
export function build(sendTo, values, redraw, kindAtOpen) {
  send = sendTo;                                                     // every change goes out through it
  opened = { theme: false, font: false };                            // closed at every opening
  const press = (name) => () => { opened[name] = !opened[name]; redraw(); };  // a press opens it, a second closes it
  const themes = div("settings-list settings-themes");               // the palettes
  const fonts = div("settings-list settings-fonts");                 // the families
  parts = { kindAtOpen, theme: fold("Theme", press("theme")), themes, themeList: makeList(themes),  // clipped lists
    kind: div("settings-note settings-kind"), font: fold("Font", press("font")), fonts, fontList: makeList(fonts),
    fontField: field("settings-font-field", "a font family", (value) => send("font", { family: value })),
    fontNote: div("settings-note settings-font-note"), size: buildSize(values), zoom: buildZoom() };  // by name
  return [parts.theme.box, themes, parts.kind, parts.font.box, fonts, parts.fontField.box, parts.fontNote,
    parts.size.box, parts.zoom.box];                                 // placed by the panel, in this order
}

/**
 * Draw the group from what is known now; what a closed row holds is hidden.
 * @param {object} values `state.settings.values`
 * @param {object} reads the answers of `themes` and `fonts`, once they came
 * @param {string|null} kind the palette's kind as pushed (dark or light)
 */
export function draw(values, reads, kind) {
  parts.themeList.setRows(themeRows(values.palette, reads.themes));  // the palettes, the chosen one inverse
  parts.kind.textContent = parts.kindAtOpen && kind && kind !== parts.kindAtOpen ? "sessions started before this "
    + `change keep their ${parts.kindAtOpen} theme until they are restarted` : "";  // a session keeps its launch's
  drawFonts(values.font, reads.fonts);                               // the families, or a field
  parts.size.value.textContent = `${values.size} px`;                // the size
  parts.zoom.value.textContent = `${values.zoom} %`;                 // the zoom
  const listed = reads.themes && reads.themes.ok ? reads.themes.result : [];  // the palettes, once read
  const t = listed.find((p) => p.name === values.palette);           // the chosen one's entry
  foldEnd(parts.theme, opened.theme, span("settings-state", values.palette), ...(t && !t.problem ? [chip(t)] : []));
  foldEnd(parts.font, opened.font, span("settings-state", values.font));  // the family
  for (const el of [parts.themes, parts.kind]) el.hidden = !opened.theme;  // built, hidden while closed
  for (const el of [parts.fonts, parts.fontNote]) el.hidden = !opened.font;  // the same
  if (!opened.font) parts.fontField.box.hidden = true;               // the field too (shown only with no list)
}

/**
 * The size row: the word, `−`, the value in 48 px, `+`.
 * @param {function(): object} values the pushed values now
 * @returns {object} its elements
 */
function buildSize(values) {
  const r = row("Text size");                                        // 40 px, the word at the left
  const value = span("settings-size");                               // `13 px`
  const step = (by) => () => send("size", { px: Number(values().size) + by });  // one px each way
  r.end.append(button("settings-step", "−", step(-1), "Smaller text"), value,
    button("settings-step", "+", step(1), "Larger text"));           // in the drawn order
  return { box: r.box, value };                                      // by name
}

/**
 * The zoom row: the word, `−`, the percent in 48 px, `+`; each a step of the backend's.
 * @returns {object} its elements
 */
function buildZoom() {
  const r = row("Zoom");                                             // 40 px, the word at the left
  const value = span("settings-size settings-zoom");                 // `100 %`
  r.end.append(button("settings-step", "−", () => send("zoom-out", {}), "Zoom out"), value,
    button("settings-step", "+", () => send("zoom-in", {}), "Zoom in"));  // the size row's order
  return { box: r.box, value };                                      // by name
}

/**
 * The palettes' rows: name, note, swatches on the palette's own ground; the chosen one inverse.
 * @param {string} chosen `state.settings.values.palette`
 * @param {object} [answer] the `themes` answer, once it came
 * @returns {HTMLElement[]} the rows
 */
function themeRows(chosen, answer) {
  if (!answer) return [];                                            // not yet
  if (!answer.ok) return [said("settings-row", refused("themes", answer.error))];  // said, never an empty list
  return answer.result.map((t) => {                                  // one row per palette
    const r = div(`settings-row${t.name === chosen ? " chosen" : ""}`);  // the chosen one inverse
    const failed = t.failed.length ? ` · ${t.failed.join(", ")}: the text colour` : "";  // which roles failed a limit
    r.append(span("settings-name", t.name), span("settings-sub", t.problem ? t.problem.message : t.note + failed));
    if (!t.problem) r.append(chip(t));                               // its swatches
    r.addEventListener("click", () => send("palette", { name: t.name }));  // applied at once
    return r;                                                        // in the list
  });
}

/**
 * A palette's six swatches on its own ground (colours the backend gave, never written here).
 * @param {object} t one entry of `themes`
 * @returns {HTMLElement} the chip
 */
function chip(t) {
  const el = span("settings-chip");                                  // padding 4, gap 4
  el.style.background = t.ground;                                    // the palette's own ground
  for (const colour of t.swatches) {                                 // purple, blue, green, yellow, orange, red
    const sq = span("settings-swatch");                              // 12×12
    sq.style.background = colour;                                    // as derived, limits applied
    el.append(sq);                                                   // in order
  }
  return el;                                                         // at the row's right
}

/**
 * The families, each drawn in itself; with no list, a field that takes any family.
 * @param {string} chosen `state.settings.values.font`
 * @param {object} [answer] the `fonts` answer, once it came
 */
function drawFonts(chosen, answer) {
  const listed = Boolean(answer && answer.ok && Array.isArray(answer.result.families));  // a list came
  parts.fontNote.textContent = listed && answer.result.terminal ? "the terminal's own first" : "";  // a family read
  parts.fontField.box.hidden = !answer || listed;                    // the field without a list
  if (answer && !listed && !parts.fontField.input.value) parts.fontField.input.value = chosen;  // as it is now
  if (!listed) return parts.fontList.setRows(answer && !answer.ok ? [said("settings-row", refused("fonts", answer.error))] : []);
  parts.fontList.setRows(answer.result.families.map((family) => {    // one row per family, the terminal's first
    const r = div(`settings-row settings-font${family === chosen ? " chosen" : ""}`);  // the chosen one inverse
    r.textContent = family;                                          // its name
    r.style.fontFamily = `"${family.replace(/["\\]/g, "\\$&")}", monospace`;  // drawn in itself
    r.addEventListener("click", () => send("font", { family }));     // applied at once
    return r;                                                        // in the list
  }));
}
