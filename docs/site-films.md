# The site's films

The page in `site/` plays two films, each a copy of a film build kept under `site/media/`, each with a poster under
`site/media2/`:

| on the page | film | poster | what names its length |
|---|---|---|---|
| the first screen (`#film`) | `site/media/haides.mp4` | `site/media2/poster.jpg` | its `aria-label`, «HAIDES in 1 minute 28» |
| the tour (`#tour-film`) | `site/media/haides-long.mp4` | `site/media2/tour-poster.jpg` | its `aria-label`, «The HAIDES tour, 4 minutes 31», and the line under «See it in action» |

This document lives outside `site/` on purpose: GitHub Pages publishes that folder whole.

## Swapping a film

From the repository's root. `FILMS` is the folder the film builds write to (it holds `short/` and `long/`), `CUT` the
folder of the chosen cut inside it:

    cp "$FILMS/short/$CUT/haides-short-1080-sound.mp4" site/media/haides.mp4       # the first screen's film
    cp "$FILMS/long/$CUT/haides-long-1080-sound.mp4" site/media/haides-long.mp4    # the tour

Then read each film's length with the tests' own reader (the `mvhd` box, no player needed):

    .venv/bin/python -c "from pathlib import Path; from tests.unit.test_site import film_seconds; \
      print(film_seconds(Path('site/media/haides.mp4')), film_seconds(Path('site/media/haides-long.mp4')))"

and make the page say it, rounded to the second (88.0 s is «1 minute 28», 271.2 s «4 minutes 31»):

- the first screen: `aria-label="HAIDES in … minute(s) …"` on `#film`;
- the tour: `aria-label="The HAIDES tour, … minutes …"` on `#tour-film` and «The whole tour, … minutes …» under its
  heading; when the tour itself changed, every `data-t` (the chapters, the five «Watch it in the tour» panels, the six
  small cards) re-derived from the tour build's own chapter list (its `chapters.txt`: the chapter's start, plus the
  offset the part uses today), and the time each one shows (`m:ss`, the second rounded down) with it. Never shift the
  values by hand.

`OPEN_AT` in `site/site.js` (5.6) is the second the first screen's film opens at: the logo picture of its 6.0 s
opening, which `site/media2/poster.jpg` shows. Every cut so far shares that opening; should it change, both follow it.

## The pictures

Every still is cut from the film builds' own frames (their PNG frames, 3840 × 2160; a window-only frame where a crop
would cut a caption), never from the encoded films, and never edited:

- `site/media2/poster.jpg`: the first screen's film at `OPEN_AT` (frame 168 at 30 frames a second), 1920 × 1080.
- `site/media2/tour-poster.jpg`: the tour's chapter «The list», the whole frame, 1920 × 1080.
- `site/media2/list.jpg`, `ready.jpg`, `alone.jpg`, `diff.jpg`, `reopen.jpg`: the five feature panels, 1200 × 750.
- `site/media2/t-*.jpg`: the six small cards, 640 × 400.

An ffmpeg with an H.264 decoder can take a frame from a film instead (`ffmpeg -ss S -i <film> -frames:v 1 -q:v 3
<picture>`); a build that has only the OpenH264 encoder cannot read the film.

## Then

    .venv/bin/python -m pytest -q tests/unit/test_site.py tests/unit/test_docs_links.py

`test_every_time_the_page_names_lies_inside_its_film` fails while a label or a line says another length than its
film's, or a `data-t` lies past the tour's end or shows another time than the one it jumps to;
`test_the_site_stays_within_its_size_budget` fails above 28 MB a file or 45 MB for the site. Look at the page once,
served from `site/` on a loopback port, at a wide and a phone-sized window.
