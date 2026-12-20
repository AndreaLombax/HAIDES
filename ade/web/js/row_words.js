// A session row's words and marks as plain values, from the pushed `state.rows` entry: the one rule for what a row
// says, read by the session list (`js/sessions`, which builds and patches the row's element from them) and by the
// session switcher (`js/switcher`, whose entries read as the list's rows). Nothing is drawn or decided here.

/**
 * What one row shows, as plain values: `n.`, the name and its dot (its tone the backend's: orange, alive or dim);
 * `folder · words` and `+n,-n`, the folder alone for a row at rest (the backend's words "" where it would say «your
 * turn»), but `folder · ` before a pending press, drawn in the words' place; what the dot means and the raw values
 * in its hint; the class `pinned` on a row the person pinned (the list's sheet draws the pin under the row's number
 * from it: `js/pin` `pinMark`, bar.css).
 * @param {object} row `model/state.RowState`
 * @param {boolean} selected drawn as an inverse block
 * @param {string} pending a pending press's words, drawn in place of the words and the wait; "" for none
 * @param {number} place its number among the rows the filter draws; 0: its own
 * @returns {object} the row's parts
 */
export function drawn(row, selected, pending, place) {
  return {
    key: row.key, cls: `row${selected ? " selected" : ""}${row.attachable ? "" : " still"}${row.pinned ? " pinned" : ""}`,
    pinned: Boolean(row.pinned),                                     // on top: the edit mode's control's words
    num: `${place || row.number}.`, name: row.name || row.folder, dotCls: `dot ${row.tone}`,  // line 1; its tone
    dot: row.group === "interactive" ? "○" : "●",                    // hollow: open elsewhere
    where: row.words || pending ? `${row.folder} · ` : row.folder,   // at rest with nothing pending: the folder alone
    wordsCls: `words${row.orange ? " orange" : ""}`, words: row.words, title: hint(row),  // line 2
    counts: row.counts_seen ? null : row.counts,                     // seen on its Diff tab: none drawn
    waited: row.waited ? ` · ${row.waited}` : "", pending,           // how long it needs you; a pending press
  };
}

/**
 * A row's hint: what its dot and words mean, in the backend's words (`row.hint`), then both its names
 * when the app's label stands in Claude Code's, the raw `state`, `status`, `waitingFor`, its folder, and who
 * started it when a caller did.
 * @param {object} row `model/state.RowState`
 * @returns {string} one line per fact
 */
export function hint(row) {
  const raw = `state: ${row.state ?? "—"} · status: ${row.status ?? "—"} · waitingFor: ${row.waiting_for ?? "—"}`;
  const names = row.name !== row.listed_name ? `named here «${row.name}» · Claude Code's name: ${row.listed_name || "none"}` : "";
  return [row.hint, names, raw, `cwd: ${row.cwd}`, row.caller ? `started by ${row.caller}` : ""].filter(Boolean).join("\n");
}
