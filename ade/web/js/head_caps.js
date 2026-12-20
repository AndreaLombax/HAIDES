// The left bar's heads: their icons on the label's capitals (task p9c2e1, the person: «sessions label and icons are
// disaligned»). A head centres its parts on its line, but the label's capitals do not stand on that middle: the text
// is drawn on a whole-pixel baseline, and a hinted cap height (9 px at 13 px) is odd, so the capitals' middle falls half
// a pixel off a whole-pixel line's middle, and the icons looked half a pixel low. `align` measures, on the Sessions
// label, how far the capitals' middle stands from its head's middle (the baseline as drawn, rounded to a whole pixel,
// less half the cap height of «H», both from the browser's own text metrics for the label's computed font) and writes
// it, in half pixels, to `#bar` as `--caps-shift`; bar.css moves the heads' icons by it (their drawings only: no box
// moves, so nothing else in the head shifts). Every head of the bar draws its label in the same font and stands on a
// whole pixel, so the one figure serves the three. A hidden head measures nothing and keeps the last figure.
// A leaf: no import.

const pen = new OffscreenCanvas(1, 1).getContext("2d");              // the browser's text metrics, nothing drawn

/**
 * Measure the capitals' offset on `label` inside `head` and write it to the bar as `--caps-shift`.
 * @param {HTMLElement} label the head's label (its words a text node of its own)
 * @param {HTMLElement} head the head line that centres its parts
 */
export function align(label, head) {
  const bar = head.closest("#bar");                                  // where the figure is written
  const text = [...label.childNodes].find((n) => n.nodeType === 3 && n.textContent.trim());  // the label's words
  if (!bar || !text) return;                                         // not placed, or no words
  const range = document.createRange();                              // the words' own box
  range.selectNodeContents(text);                                    // the text node
  const box = range.getBoundingClientRect(), line = head.getBoundingClientRect();  // the words; the head
  if (!box.height || !line.height) return;                           // hidden: nothing to measure
  const style = getComputedStyle(label);                             // the label's font as drawn
  pen.font = `${style.fontWeight} ${style.fontSize} ${style.fontFamily}`;  // weight, size, family list
  const m = pen.measureText("H");                                    // a flat capital: its top is the cap height
  const caps = Math.round(box.top + m.fontBoundingBoxAscent) - m.actualBoundingBoxAscent / 2;  // the capitals' middle
  const shift = Math.round((caps - (line.top + line.height / 2)) * 2) / 2;  // from the line's middle, in half pixels
  const value = `${shift}px`;                                        // the variable's value
  if (bar.style.getPropertyValue("--caps-shift") !== value) bar.style.setProperty("--caps-shift", value);  // changed
}
