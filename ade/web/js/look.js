// The look's small builders, shared by the page's modules: a span with its classes, a small control
// (a glyph or an icon that sends one command when clicked), an icon of the one family the page draws (Lucide's,
// `js/lucide`), a file kind's glyph, a key and its word, and `+n,-n` coloured as added and removed lines. They build elements and decide
// nothing: every word and value comes from the caller.
import { LUCIDE, lucide } from "./lucide.js";                        // the drawings, Lucide's own

export const ICONS = LUCIDE;                                         // the icons a module may name: Lucide's table
const KIND_ICONS = {                                                 // a file's kind (`model.filekind`) → its glyph
  code: "file-code", text: "file-text", pdf: "file-type", image: "file-image", data: "file-braces",
  table: "file-spreadsheet", archive: "file-archive", binary: "file-digit",
};

/**
 * A span with its classes and a text.
 * @param {string} cls its classes
 * @param {string} [text] its text (never HTML)
 * @returns {HTMLElement} the span
 */
export function span(cls, text = "") {
  const el = document.createElement("span");                         // inline
  el.className = cls;                                                // styled by the style sheets
  el.textContent = text;                                             // never HTML
  return el;                                                         // placed by the caller
}

/**
 * An icon of `ICONS`, 16 px (`--icon`), drawn in the current text colour (style.css's `.icon`).
 * @param {string} name a key of `ICONS` (Lucide's name)
 * @returns {SVGElement} the icon
 */
export function icon(name) {
  return lucide(name, "icon");                                       // Lucide's drawing, sized and stroked
}

/**
 * The glyph of a file's kind, one per kind, marked `kind-<kind>` so that diff.css colours it by the palette's role for
 * that kind (code blue, data yellow, image purple, table green, pdf red, text and other in the text colour, archive
 * and binary dim; never the state colours' orange, never the selection's accent); a kind of no table, or none, draws a
 * plain file marked `kind-other`.
 * @param {string} [kind] a kind of `model.filekind`
 * @returns {SVGElement} the icon
 */
export function kindIcon(kind) {
  const known = KIND_ICONS[kind] ? kind : "other";                   // a kind of the table, or the plain file's
  return lucide(KIND_ICONS[kind] || "file", `icon file-icon kind-${known}`);  // the kind's drawing, marked for colour
}

/**
 * A key and its word, as the key menu and the empty pane show them: one inline span holding the key (`key-key`, in the
 * text colour, style.css) and the word after a space, so that its text reads `n new session` as before.
 * @param {string} key the chord as drawn (`n`, `↵`, `ctrl+q`)
 * @param {string} word what it does
 * @returns {HTMLElement} the span
 */
export function keyWord(key, word) {
  const el = span("key-word");                                       // inline: the space stays a space
  el.append(span("key-key", key), ` ${word}`);                       // the key bright, the word in its parent's tone
  return el;                                                         // placed by the caller
}

/**
 * A small control: a glyph or an icon in a 24 px box that runs `onClick`. Not focusable, like the tabs: a click
 * moves the focus as a click on any other part of the page does.
 * @param {string|SVGElement} face the glyph, or an icon of `icon()`
 * @param {string} title its hint and accessible name
 * @param {function(): void} onClick what it does
 * @returns {HTMLElement} the control
 */
export function control(face, title, onClick) {
  const el = span("ctl");                                            // a 24 px box (style.css)
  el.setAttribute("role", "button");                                 // read as a button
  el.setAttribute("aria-label", title);                              // its name
  el.title = title;                                                  // its hint
  el.append(face);                                                   // the glyph or the icon
  el.addEventListener("click", onClick);                             // what it does
  return el;                                                         // placed by the caller
}

/**
 * `+n,-n` as pushed, the added count green and the removed red; a zero side is left out, as is the comma then.
 * @param {{added: number, removed: number}|null} counts the counts, or null when the state has none
 * @returns {HTMLElement} a span, empty without counts
 */
export function counts(counts) {
  const el = span("counts");                                         // at the right of its line
  if (!counts) return el;                                            // nothing pushed: nothing drawn
  if (counts.added) el.append(span("added", `+${counts.added}`));    // green
  if (counts.added && counts.removed) el.append(",");                // both sides: a comma between
  if (counts.removed) el.append(span("removed", `-${counts.removed}`));  // red
  return el;                                                         // placed by the caller
}
