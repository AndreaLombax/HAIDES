'use strict';
/**
 * The launch page: what the window shows from its first frame until the backend's page replaces it, ONE `data:`
 * document built here (as `message.js` builds its own). On the kept ground, the 36-unit mark as the page's
 * `js/mark.js` draws it (its numbers copied here, its rest parts in the kept `dim`, its lit square in the kept `accent`
 * with the same soft aura of its own colour, so that the mark does not change when the page takes over), ALWAYS in
 * the window's middle, at the kept `mark`'s size when one is kept (the start card's mark as last drawn, so at the
 * zoom it was drawn at), else at 64 px: the start card's mark stands on the same middle (`ade/web/centre.css`), so
 * the mark never moves when the page takes over. Of the kept rectangle only its size is read (its place and viewport
 * stay kept, unread). The lit square breathes, opacity 0.4 to 1 and back once every 2.4 s, by a CSS
 * animation, still at 1 when the desktop asks for reduced motion; its phase is the wall clock's (`animation-delay`
 * minus `now` modulo 2.4 s, `now` given by the caller), as the page's launch layer takes it (`ade/web/js/first_paint.js`),
 * so that the two documents breathe as one across the swap.
 *
 * A start that fails before the page's address says why on the same page: the words under the mark in `dim`, escaped
 * (they can carry the backend's last lines), and the square still. The title is the product's name. No script, no
 * link, no outside resource: the same content policy as the message's (`default-src 'none'; style-src
 * 'unsafe-inline'`). The page holds three colours, a rectangle and the words, nothing else of the person's.
 */
const { POLICY, escaped } = require('./message');                            // the message's policy and its escape

const VIEWBOX = '-6 -6 48 48';                                               // the drawing 42 units wide inside 48
const REST36 = [                                                             // the 36-unit mark: the stem, the bar, the pane
  ['rect', { x: 0, y: 0, width: 9, height: 36, rx: 1.5 }],
  ['rect', { x: 8, y: 14, width: 12, height: 8 }],
  ['path', { 'fill-rule': 'evenodd', d: 'M25.5 22H34.5A1.5 1.5 0 0 1 36 23.5V34.5A1.5 1.5 0 0 1 34.5 36H25.5A1.5 1.5 0 0 '
    + '1 24 34.5V23.5A1.5 1.5 0 0 1 25.5 22ZM27 25V33H33V25Z' }],
];
const LIT36 = { x: 24, y: 0, width: 12, height: 14, rx: 1.5 };               // its lit square
const BLUR = 2.2;                                                            // the aura's deviation, the card's first mark's
const SLOPE = 0.75;                                                          // the aura at three quarters
const REGION = { x: '-80%', y: '-80%', width: '260%', height: '260%' };      // room for the glow
const CENTRED = 64;                                                          // the mark's size with no kept rectangle
const GAP = 24;                                                              // between the mark and the words
const BREATH = 'breath 2.4s ease-in-out infinite';                           // one breath every 2.4 s
const PERIOD_MS = 2400;                                                      // the same, in ms: the phase's modulo
const LOW = 0.4;                                                             // the breath's lowest opacity

/** @param {string} name an element's name @param {object} attrs its attributes @returns {string} the element, empty */
function element(name, attrs) {
  const text = Object.entries(attrs).map(([key, value]) => ` ${key}="${escaped(value)}"`).join('');  // each attribute
  return `<${name}${text}/>`;                                                // self-closed, as SVG allows
}

/** @param {{dim: string, accent: string}} look the colours @returns {string} the mark's drawing, inline (no namespace) */
function drawing(look) {
  const region = { id: 'aura', ...REGION };                                  // the aura's own filter
  const filter = `<filter${Object.entries(region).map(([k, v]) => ` ${k}="${v}"`).join('')}>`
    + element('feGaussianBlur', { in: 'SourceGraphic', stdDeviation: BLUR, result: 'b' })
    + `<feComponentTransfer in="b" result="s">${element('feFuncA', { type: 'linear', slope: SLOPE })}</feComponentTransfer>`
    + '<feMerge><feMergeNode in="s"/><feMergeNode in="SourceGraphic"/></feMerge></filter>';  // the glow under the square
  const rest = REST36.map(([name, attrs]) => element(name, attrs)).join('');  // the stem, the bar, the pane
  const lit = element('rect', { ...LIT36, class: 'lit', fill: look.accent, filter: 'url(#aura)' });  // the lit square
  return `<svg class="mark" viewBox="${VIEWBOX}" aria-hidden="true"><defs>${filter}</defs>`
    + `<g fill="${look.dim}">${rest}</g>${lit}</svg>`;                       // the whole drawing
}

/**
 * @param {?{size: number}} mark the kept rectangle, or none
 * @returns {{box: string, under: string}} the mark's place (CSS): the window's middle at the kept size, else at 64 px;
 *   and the words' top, under it
 */
function placed(mark) {
  const kept = Boolean(mark) && Number.isFinite(mark.size) && mark.size > 0;  // a size to draw at
  const size = kept ? mark.size : CENTRED;                                   // the kept one, or the first start's
  const half = size / 2;                                                     // around the centre
  return { box: `left:calc(50% - ${half}px);top:calc(50% - ${half}px);width:${size}px;height:${size}px`,
    under: `calc(50% + ${half + GAP}px)` };                                  // the window's middle, the words under it
}

/**
 * The launch page.
 * @param {object} o what it shows
 * @param {string} o.name the product's name (the title)
 * @param {{ground: string, accent: string, dim: string, mark?: object}} o.look the kept colours and rectangle (each
 *   colour already `#rrggbb`, the rectangle whole: `window_state.js`)
 * @param {string} [o.words] a failure's words: shown under the mark, the square still
 * @param {number} [o.now] the wall clock, ms since the epoch (`Date.now()`): the breath's phase; none: no phase
 * @returns {string} a `data:` address
 */
function page({ name, look, words, now }) {
  const { box, under } = placed(look.mark);                                  // the mark's place
  const still = typeof words === 'string';                                   // a failure: no breath
  const phase = Number.isFinite(now) ? `;animation-delay:-${Math.round(now) % PERIOD_MS}ms` : '';  // the clock's
  const lit = still ? '.lit{opacity:1}'                                      // the square still
    : `.lit{animation:${BREATH}${phase}}@keyframes breath{0%,100%{opacity:${LOW}}50%{opacity:1}}`  // or breathing,
      + '@media (prefers-reduced-motion: reduce){.lit{animation:none;opacity:1}}';  // in phase; still when asked
  const style = `html,body{margin:0;height:100%;overflow:hidden;background:${look.ground}}`
    + `.mark{position:absolute;overflow:visible;${box}}${lit}`
    + `.words{position:absolute;left:24px;right:24px;top:${under};bottom:16px;margin:0;overflow:auto;color:${look.dim};`
    + 'font:14px/1.45 sans-serif;text-align:center;white-space:pre-wrap;overflow-wrap:anywhere}';  // plain text
  const said = still ? `<p class="words">${escaped(words)}</p>` : '';         // the words, as text
  const html = `<!doctype html><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="${POLICY}">`
    + `<title>${escaped(name)}</title><style>${style}</style><body>${drawing(look)}${said}</body>`;  // the whole page
  return `data:text/html;charset=utf-8,${encodeURIComponent(html)}`;         // loaded from memory
}

module.exports = { BLUR, CENTRED, LIT36, PERIOD_MS, REGION, REST36, SLOPE, VIEWBOX, page };  // read by main.js and the checks
