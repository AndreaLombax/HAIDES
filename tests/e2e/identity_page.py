"""What the identity's page checks share (the mark always shown, the About panel): the marks on screen as drawn, the
About panel's rows, where the keys are, a real press on a point held apart from its release.
"""
from __future__ import annotations

from tests.e2e.pane_page import press, release                              # a press, its release

MARKS = """(() => { const out = [];
  for (const el of document.querySelectorAll('.mark-ctl')) {
    const r = el.getBoundingClientRect(), cs = getComputedStyle(el);
    if (!(r.width > 0 && cs.visibility === 'visible' && !el.closest('[hidden]'))) continue;
    const svg = el.querySelector('svg.mark-svg'), s = svg ? svg.getBoundingClientRect() : null;
    const cx = r.left + r.width / 2, cy = r.top + r.height / 2, hit = document.elementFromPoint(cx, cy);
    out.push({where: el.closest('#topbar') ? 'bar' : el.closest('#controls') ? 'line' : el.closest('#filepane') ? 'file' : 'other',
      name: el.getAttribute('aria-label'), box: [r.left, r.top, r.width, r.height].map(Math.round),
      drawing: s ? [Math.round(s.width * 100) / 100, Math.round(s.height * 100) / 100] : null,
      inside: r.left >= 0 && r.top >= 0 && r.right <= innerWidth && r.bottom <= innerHeight,
      topmost: !!hit && hit.closest('.mark-ctl') === el, centre: [cx, cy]}); }
  return out; })()"""                                                        # every mark shown, as drawn
CONTROLS = "[...document.querySelectorAll('#controls .ctl')].map((c) => c.getAttribute('aria-label'))"  # the line's
KEYS = """(a => !a || a === document.body ? 'body' : a.closest('#sessions') ? 'list' : a.closest('#term') ? 'terminal'
  : a.closest('#panel') ? 'panel' : a.id || a.className || a.tagName)(document.activeElement)"""  # where the keys are
ABOUT_OPEN = ("(p => !p.hidden && document.getElementById('pane').dataset.panel === 'about' && "
              "!!p.querySelector('.panel-about'))(document.getElementById('panel'))")  # the About panel open
HELP_OPEN = ("(p => !p.hidden && document.getElementById('pane').dataset.panel === 'help')"
             "(document.getElementById('panel'))")                           # the help panel open
ABOUT = """(() => { const box = document.querySelector('#panel .panel-about'); if (!box) return null;
  const word = box.querySelector('svg.wordmark');
  return {title: document.getElementById('pane-title').innerText, wordmark: word && word.getAttribute('aria-label'),
    rows: [...box.querySelectorAll('.about-rows .help-row')].map((r) => [r.querySelector('.help-name').innerText,
      r.querySelector('.help-what').innerText]),
    foot: (f => f && f.innerText)(box.querySelector('.settings-foot'))}; })()"""  # the panel as drawn


async def held_press(person, x: float, y: float) -> str:
    """A real press at (x, y) held apart from its release: where the keys are while the button is down."""
    page = await person.front()                                              # in front: frames run
    await press(page, x, y)                                                  # down
    held = await person.page.eval(KEYS)                                      # the focus while the button is down
    await release(page, x, y)                                                # up: a click
    return held                                                              # read before the click's effects


async def marks(person) -> list:
    """Every mark shown now, as drawn."""
    return await person.page.eval(MARKS)                                     # plain values
