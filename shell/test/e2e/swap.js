'use strict';
/**
 * The end-to-end entry's mode `swap` (`entry.js`): the window's frames recorded (`frames.js`) while the address is
 * held back and the window shows the launch page, through the page's navigation, until 500 ms after the page said
 * `ready`; then the places read (the launch page's mark as drawn there, the card's mark, the page's own first paint
 * and the launch layer's mark as it drew it, when the page drew one) and the frames summed up in the report: how
 * many came, where each held the mark, and those without it before the page's first paint (the window between the two
 * documents) and from it on (the page). The runner (`run.js`, `swapRun`) starts it twice over the same folders: with
 * no kept mark, then in a window of the size the first start kept its card's mark in. No address in the report.
 */
const fs = require('node:fs');                                               // the pictures
const path = require('node:path');                                           // their names
const { barDrawn, corner, markAt, record } = require('./frames');            // the window's frames, read

const AFTER_MS = 500;                                                        // recorded this long after `ready`
const KEPT_MS = 800;                                                         // then the page's look, kept (its 500 ms)
const FIRST_PAINT = `(() => { const p = performance.getEntriesByName('first-paint')[0];
  return p ? performance.timeOrigin + p.startTime : null; })()`;             // the page's first paint, epoch ms
const LAYER = `(() => { const root = document.documentElement, state = root.dataset.state; delete root.dataset.state;
  const svg = document.querySelector('#launch svg'), r = svg && svg.getBoundingClientRect();
  if (state !== undefined) root.dataset.state = state;
  return { on: root.hasAttribute('data-launch'), x: r && r.left, y: r && r.top, size: r && r.width };
})()`;                                                                       // the layer's mark, read with the state off
                                                                             // for one synchronous reading, then put back

/**
 * The mode: the frames across the swap, the places, the summary.
 * @param {object} e the entry's parts: `report`, `BrowserWindow`, `until`, `wait`, `stateOf`, `launchPage`,
 *   `LAUNCH_MARK` (the launch page's mark as drawn), `CARD_MARK` (the card's)
 */
async function seen(e) {
  const { report, until, wait } = e;                                         // the entry's own
  const win = await until(async () => e.BrowserWindow.getAllWindows()[0]);   // made at ready
  if (!win) return;                                                          // said by `report.ready` missing
  const contents = win.webContents;                                          // its page
  const rec = record(win, { how: process.env.E2E_FRAMES_HOW, keep: Boolean(process.env.E2E_FRAMES_DIR) });  // from now
  report.launchShown = Boolean(await until(async () => e.launchPage(contents.getURL())));  // the launch page, held
  report.launchMark = await until(async () => contents.executeJavaScript(e.LAUNCH_MARK).catch(() => null));  // drawn
  await until(async () => contents.getURL().startsWith('http:'));            // the address came
  report.ready = Boolean(await until(async () => (await e.stateOf(win)) === 'ready'));  // the page's own state
  await wait(AFTER_MS);                                                      // a little more of the page
  const { frames, times } = await rec.stop();                                // the recording
  report.cardMark = await contents.executeJavaScript(e.CARD_MARK);           // the card's mark, or null
  report.layer = await contents.executeJavaScript(LAYER);                    // the layer's place, if any
  times.paint = await contents.executeJavaScript(FIRST_PAINT);               // when the page first painted
  const lm = report.launchMark;                                              // `{mark: [x, y, w, h], inner}`
  const places = { launch: lm && lm.mark ? { x: lm.mark[0], y: lm.mark[1], size: lm.mark[2] } : null,
    card: report.cardMark };                                                 // where the mark may stand
  report.swap = { how: process.env.E2E_FRAMES_HOW === 'poll' ? 'poll' : 'subscription', ...summary(frames, times,
    places) };                                                               // what the window showed
  if (process.env.E2E_FRAMES_DIR) pictures(frames, times, places, process.env.E2E_FRAMES_DIR);  // a picture run
  await wait(KEPT_MS);                                                       // the page's look, kept for the next start
  report.done = true;                                                        // every step ran
}

/**
 * @param {object} f a frame @param {{launch: ?object, card: ?object}} places the two places
 * @returns {string} where it holds the mark: `both` (the two places one), `launch`, `card`, or `none`
 */
function where(f, places) {
  const launch = markAt(f, places.launch);                                   // at the launch page's place
  const card = markAt(f, places.card);                                       // at the card's
  return launch && card ? 'both' : (launch ? 'launch' : (card ? 'card' : 'none'));  // named
}

/**
 * The frames summed up, every time in ms from the navigation's start.
 * @param {Array} frames the recorded frames, in order
 * @param {object} times `start`, `commit`, `finish`, `paint` (ms since the epoch, or null)
 * @param {object} places the two places
 * @returns {object} `count`; `pre` and `page` (`frames`, `none`: those without the mark, `ms`: how long they stood,
 *   `at`: the places read); `times`; `moved`: the first frame with the mark at the card's place alone; `segments`:
 *   runs of one reading
 */
function summary(frames, times, places) {
  const rel = (t) => (t === null || t === undefined || times.start === null ? null : Math.round(t - times.start));
  const read = frames.map((f, i) => ({ t: f.t, next: (frames[i + 1] || f).t, at: where(f, places), bar: barDrawn(f),
    ground: corner(f) }));                                                   // each frame's reading
  const after = read.filter((k) => times.start !== null && k.t >= times.start);  // from the navigation on
  const theirs = (k) => Boolean(times.paint) && (k.t >= times.paint || k.bar);  // the page's: from its first paint, or
                                                                             // its top bar drawn (a clock's edge)
  const pre = after.filter((k) => !theirs(k));                               // before the page's first paint
  const page = after.filter(theirs);                                         // from it on
  const without = (list) => ({ frames: list.length, none: list.filter((k) => k.at === 'none').length,
    ms: Math.round(list.filter((k) => k.at === 'none').reduce((sum, k) => sum + (k.next - k.t), 0)),
    at: [...new Set(list.map((k) => k.at))] });                              // and every place read in them
  const moved = after.find((k) => k.at === 'card');                          // the mark at the card's place alone
  return { count: frames.length, before: frames.length - after.length, pre: without(pre), page: without(page),
    times: { commit: rel(times.commit), paint: rel(times.paint), finish: rel(times.finish),
      end: rel(after.length ? after[after.length - 1].t : null) }, moved: moved ? rel(moved.t) : null,
    segments: segments(after, rel) };
}

/**
 * @param {Array} read the frames' readings from the navigation on
 * @param {function(number): number} rel a time from the navigation's start
 * @returns {string[]} each run of one reading: `<where>[+bar] <ground> <from>-<to> ms (<n>)`
 */
function segments(read, rel) {
  const out = [];                                                            // the runs
  for (const k of read) {                                                    // each frame
    const name = `${k.at}${k.bar ? '+bar' : ''} ${k.ground}`;                // where the mark is; the bar; the ground
    const last = out[out.length - 1];                                        // the run so far
    if (last && last.name === name) { last.to = k.next; last.n += 1; }       // the same: longer
    else out.push({ name, from: k.t, to: k.next, n: 1 });                    // another: a new run
  }
  return out.map((s) => `${s.name} ${rel(s.from)}-${rel(s.to)} ms (${s.n})`);  // as text
}

/**
 * A picture run: the launch page's last frame, the page's first, the first without the mark and the last, in full.
 * @param {Array} frames the frames @param {object} times their moments @param {object} places the two places
 * @param {string} dir where they go (the runner's)
 */
function pictures(frames, times, places, dir) {
  const tag = process.env.E2E_FRAMES_TAG || 'swap';                          // the start's name
  const after = frames.filter((f) => times.start !== null && f.t >= times.start);  // from the navigation on
  const chosen = { launch: frames.filter((f) => !after.includes(f)).pop(), 'first-page': after.find((f) => times.paint
    && f.t >= times.paint), 'no-mark': after.find((f) => where(f, places) === 'none'), end: frames[frames.length - 1] };
  fs.mkdirSync(dir, { recursive: true });                                    // the run's folder
  for (const [name, f] of Object.entries(chosen)) {                          // each picture
    if (f) fs.writeFileSync(path.join(dir, `${tag}-${name}.png`), (f.full || f.small).toPNG());  // full when kept
  }
}

module.exports = { seen, summary };                                          // read by entry.js
