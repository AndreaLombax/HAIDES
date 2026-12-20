// The site's one script, a file of the site itself (the page's policy refuses any other): the intro and the first
// screen's film (it starts by itself from its first picture once that has come in; sound asked for, else muted until a press; its fade; pause and play; enlarge; its controls, shown
// while the pointer moves), the tour's chapters, the rise into view, the copy button, the two long sections' index.
// No request, no storage, no cookie: the script only shows, hides and plays what the page holds.
const film = document.getElementById("film");                                 // the short film, first screen
const frame = document.getElementById("frame");                               // its frame
const mute = document.getElementById("mute");                                 // the sound button, top left
const pause = document.getElementById("pause");                               // the pause/play button, beside it
const hero = document.getElementById("hero");                                 // the first screen
const words = document.getElementById("words");                               // the words above the film
const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;          // less motion asked for
let started = false, wantSound = true, vol = 0, want = 0, ticking = false;   // the film's state
let stopped = false;                                                           // paused by the person: stays paused
const SHOWN_MOVE = 2000, SHOWN_TAP = 3000, HELD_SHOWN = 4000;                 // ms: after a move, a tap; the held cue

function fade() {
  // the film's volume moved a step towards `want` each frame: a fade, never a cut
  vol += (want - vol) * 0.12;                                                  // a step
  if (Math.abs(want - vol) < 0.004) vol = want;                               // arrived
  film.volume = Math.min(1, Math.max(0, vol));                                // heard
  ticking = vol !== want; if (ticking) requestAnimationFrame(fade);           // on until arrived
}
function aim(v) { want = v; if (!ticking) { ticking = true; requestAnimationFrame(fade); } }  // a new target

function drawSound() {
  // the button and the frame say whether the sound is on
  const off = film.muted || !wantSound;                                       // silent, by the browser or the person
  mute.classList.toggle("pressed", off);                                      // the crossed speaker
  frame.classList.toggle("held", started && film.muted && wantSound);          // held back by the browser: in sight
  mute.setAttribute("aria-pressed", String(off));                             // said: «Mute», pressed or not
}

const OPEN_AT = 0;                                                             // the film from its first picture (the intro's)
function start() {
  // the intro gives way to the film, from its first picture: with sound whenever the browser allows it, else silent
  if (started) return;                                                         // once
  started = true; film.currentTime = OPEN_AT; film.loop = true;                // on from the intro's picture, looping
  const asked = !!(navigator.userActivation && navigator.userActivation.hasBeenActive);  // a press or key came first
  film.muted = !asked; vol = 0; film.volume = 0;                               // with sound only after one, faded in: a
  // browser pauses a film that turns audible by itself, so one started by itself is silent until the first press
  film.play().catch(() => { film.muted = true; drawSound(); film.play().catch(() => {}); });  // refused: silent
  frame.classList.add("playing");                                             // the crossfade
  frame.classList.add("fresh"); setTimeout(() => frame.classList.remove("fresh"), HELD_SHOWN);  // the held cue, 4 s
  drawSound(); drawPlay(); place();                                            // drawn, and the volume aimed
}

function drawPlay() {
  // the pause button says whether the film plays; a paused film keeps its controls in sight
  const still = !started || film.paused;                                       // not playing
  pause.classList.toggle("pressed", still);                                    // the play triangle
  pause.setAttribute("aria-label", still ? "Play the film" : "Pause the film"); // said
  frame.classList.toggle("paused", started && film.paused);                    // the controls kept in sight
}
film.addEventListener("play", drawPlay); film.addEventListener("pause", drawPlay);  // each change drawn

const again = document.getElementById("again");                               // back to the beginning
const seek = document.getElementById("seek");                                 // the film's position, along its foot
let dragging = false;                                                          // the person holds the seek bar
const clock = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;  // 1:05
function drawSeek() {
  // the seek bar follows the film, unless the person is moving it
  if (!film.duration) return;                                                  // not known yet
  if (!dragging) { seek.max = film.duration.toFixed(1); seek.value = film.currentTime; }  // where the film is
  seek.style.setProperty("--at", `${(seek.value / seek.max) * 100}%`);          // the played part drawn
  seek.setAttribute("aria-valuetext", `${clock(Number(seek.value))} of ${clock(film.duration)}`);  // said as a time
}
film.addEventListener("timeupdate", drawSeek); film.addEventListener("loadedmetadata", drawSeek);  // kept in step
function goTo(s) {
  // the film moved to second `s`, started if it had not, and kept playing unless the person paused it
  if (!started) start();                                                       // a first press starts it
  film.currentTime = Math.max(0, Math.min(s, film.duration || s)); drawSeek(); // moved
}
seek.addEventListener("input", () => { dragging = true; goTo(Number(seek.value)); wake(tapped ? SHOWN_TAP : SHOWN_MOVE); });
seek.addEventListener("change", () => { dragging = false; drawSeek(); });     // let go
seek.addEventListener("keydown", (e) => {                                       // the arrows: five seconds a press
  const step = { ArrowLeft: -5, ArrowDown: -5, ArrowRight: 5, ArrowUp: 5 }[e.key];
  if (step) { e.preventDefault(); goTo(film.currentTime + step); }             // the bar's own small step skipped
});
again.addEventListener("click", (e) => {                                       // the circle arrow
  e.stopPropagation(); goTo(0); stopped = false; film.play().catch(() => {});  // from the first picture, playing
  wake(tapped ? SHOWN_TAP : SHOWN_MOVE);                                       // the controls kept in sight
});

function toggle() {
  // a press on the film or on its button: paused, or played again; a person's pause outlasts the scroll
  if (!started) { start(); return; }                                           // the first press starts it
  stopped = !film.paused;                                                      // pausing now, or playing again
  if (stopped) film.pause(); else film.play().catch(() => {});                 // done
}

let sleep = 0, tapped = false;                                                 // the hide timer; the last press a finger
function wake(ms) {
  // the controls shown, then hidden `ms` after the last move or tap
  frame.classList.add("awake"); clearTimeout(sleep);                           // shown, the old timer dropped
  sleep = setTimeout(() => frame.classList.remove("awake"), ms);               // hidden once the pointer rests
}
frame.addEventListener("pointerenter", (e) => {                                // the pointer onto the film
  if (e.pointerType !== "touch") frame.classList.add("over");                 // a mouse or a pen, over it
});
frame.addEventListener("pointermove", (e) => {                                 // the pointer moving over the film
  if (e.pointerType !== "touch") wake(SHOWN_MOVE);                             // shown, for 2 s after the last move
});
frame.addEventListener("pointerleave", (e) => {                                // the pointer off the film
  if (e.pointerType === "touch") return;                                       // a finger lifted: its tap decides
  clearTimeout(sleep); frame.classList.remove("awake", "over");               // hidden at once
});
frame.addEventListener("pointerdown", (e) => { tapped = e.pointerType === "touch"; });  // a finger, or not
film.addEventListener("click", () => {                                         // a press on the film itself
  if (tapped && !frame.matches(".awake, .paused")) { wake(SHOWN_TAP); return; }  // a first tap only shows them
  toggle(); wake(tapped ? SHOWN_TAP : SHOWN_MOVE);                             // else paused, or played again
});
pause.addEventListener("click", (e) => {                                       // the pause/play button
  e.stopPropagation(); toggle(); wake(tapped ? SHOWN_TAP : SHOWN_MOVE);        // the same as a press on the film
});

function heard(e) {
  // the first press anywhere: the sound fades in, unless the person turned it off
  if (e && mute.contains(e.target)) return;                                  // the button decides for itself
  if (!started || !wantSound || !film.muted) return;                          // nothing to do
  film.muted = false; vol = 0; film.volume = 0; drawSound(); place();         // fades in
}
addEventListener("pointerdown", heard); addEventListener("keydown", heard);   // a press or a key
mute.addEventListener("click", (e) => {                                       // the person's choice wins
  e.stopPropagation(); wantSound = !(wantSound && !film.muted);               // toggled
  if (wantSound) film.muted = false;                                          // on: heard
  drawSound(); place();                                                       // drawn, faded
});
document.getElementById("intro").addEventListener("click", () => start());    // a press on the intro: the film

function place() {
  // on each scroll: the film starts; out of sight it rests, unless paused by the person; its sound follows how much is seen
  const vh = innerHeight;                                                      // how tall the window is
  if (scrollY > 8 && !calm) start();                                           // the first scroll starts the film
  const r = frame.getBoundingClientRect();                                     // the film on screen
  const seen = Math.max(0, Math.min(r.bottom, vh) - Math.max(r.top, 56)) / r.height;  // its part in sight
  if (started && !stopped) {                                                   // playing unless the person paused it
    if (seen < 0.03) film.pause(); else if (film.paused) film.play().catch(() => {});  // rests out of sight
  }
  aim(started && wantSound && !film.muted ? Math.min(1, Math.max(0, (seen - 0.15) / 0.55)) : 0);  // fades with it
}
addEventListener("scroll", place, { passive: true });                         // each scroll: the film, its sound
const fit = () => words.style.setProperty("--h", words.scrollHeight + "px");  // the words' own height, for «enlarge»
addEventListener("resize", () => { fit(); place(); });                         // each resize: measured, placed
fit(); place();                                                                // drawn once
const BY_ITSELF = 1200;                                                        // ms: the first picture come in, then the film
if (!calm) setTimeout(start, BY_ITSELF);                                       // starts by itself (out of sight: it rests)

const grow = document.getElementById("grow");                                 // the enlarge button, top right
function big(on) {
  // the words folded away (on) or back (off)
  hero.classList.toggle("big", on); grow.classList.toggle("pressed", on);      // the room goes to the film
  if (on && scrollY > 0) scrollTo({ top: 0, behavior: calm ? "auto" : "smooth" });  // the first screen whole in view
  grow.setAttribute("aria-label", on ? "Reduce the film" : "Enlarge the film");  // said
}
grow.addEventListener("click", (e) => {                                       // pressed:
  e.stopPropagation(); big(!hero.classList.contains("big")); start();          // the film grows or gives the words back, and starts
});
addEventListener("keydown", (e) => { if (e.key === "Escape") big(false); });   // Esc brings the words back

const tour = document.getElementById("tour-film");                            // the long film
const chips = [...document.querySelectorAll("#chapters button")];            // its chapters
const say = (text) => { const s = document.getElementById("say"); s.textContent = ""; setTimeout(() => { s.textContent = text; }, 50); };
function playFrom(t) {
  // the tour from second `t`, said aloud with its chapter's name
  tour.currentTime = t; tour.play().catch(() => {});                           // played
  const c = chips.filter((b) => Number(b.dataset.t) <= t).pop();               // the chapter it falls in
  say(`Playing the tour from ${clock(t)}${c ? `, ${c.childNodes[c.childNodes.length - 2].textContent}` : ""}`);  // said
}
chips.forEach((b) => b.addEventListener("click", () => playFrom(Number(b.dataset.t))));  // a chapter pressed
tour.addEventListener("play", () => { wantSound = false; drawSound(); aim(0); });  // one sound at a time
tour.addEventListener("timeupdate", () => {                                   // the chapter now playing, lit
  const now = tour.currentTime;                                                // where the film is
  chips.forEach((b, i) => {                                                    // lit: the last chapter started
    const on = now >= Number(b.dataset.t) && (i === chips.length - 1 || now < Number(chips[i + 1].dataset.t));  // and the next not
    b.classList.toggle("on", on); if (on) b.setAttribute("aria-current", "true"); else b.removeAttribute("aria-current");
  });
});

const rise = new IntersectionObserver((seen) => seen.forEach((e) => {         // coming into view
  if (e.isIntersecting) { e.target.classList.add("seen"); rise.unobserve(e.target); }  // once
}), { threshold: 0.12 });                                                     // once an eighth of it is in view
document.querySelectorAll(".reveal").forEach((el) => rise.observe(el));       // every part that rises

document.querySelectorAll("[data-copy]").forEach((b) => b.addEventListener("click", async () => {  // a copy button
  const text = document.getElementById(b.dataset.copy).textContent;           // the words to copy
  try { await navigator.clipboard.writeText(text); b.textContent = "Copied"; say("The prompt is copied"); }  // copied
  catch { getSelection().selectAllChildren(document.getElementById(b.dataset.copy)); b.textContent = "Selected";
    say("The prompt is selected: press Control and C to copy it"); }        // else selected, and said
  setTimeout(() => { b.textContent = "Copy"; }, 1600);                         // back after a moment
}));

// the two long sections: the part in view is lit, its line in the section's own index too; an index line scrolls to it
document.querySelectorAll(".feat").forEach((feat) => {                         // each of the two long sections
  const parts = [...feat.querySelectorAll("[data-spy]")];                     // its parts
  const lines = [...feat.querySelectorAll(".feat-index button")];             // their index lines
  const spy = new IntersectionObserver((seen) => seen.forEach((e) => {          // the part crossing the middle band
    if (!e.isIntersecting) return;                                             // only the one arriving
    parts.forEach((x) => x.classList.toggle("on", x === e.target));            // lit alone
    lines.forEach((l) => { const on = l.dataset.go === e.target.id; l.classList.toggle("on", on);  // its index line lit too
      if (on) l.setAttribute("aria-current", "true"); else l.removeAttribute("aria-current"); });
  }), { rootMargin: "-45% 0px -45% 0px" });                                    // the band across the middle
  parts.forEach((x) => spy.observe(x));                                        // watched
  lines.forEach((l) => l.addEventListener("click", () =>                      // an index line pressed:
    document.getElementById(l.dataset.go).scrollIntoView({ behavior: "smooth", block: "center" })));  // its part, centred
});
const back = document.getElementById("back");                                // the way back after a jump
let from = 0, arrived = false;                                                 // where the person was; the tour reached
function jump(t) {
  // a feature's link or a small card: the tour scrolled into view and played from its chapter; the way back shown
  from = scrollY; arrived = false; back.hidden = false;                        // where they were reading
  document.getElementById("tour").scrollIntoView({ behavior: "smooth", block: "center" });  // to the tour
  playFrom(t);                                                                 // from the chapter
}
document.querySelectorAll(".panel .watch").forEach((w) => w.addEventListener("click", () => jump(Number(w.closest(".panel").dataset.t))));
document.querySelectorAll(".mini-card").forEach((c) => c.addEventListener("click", () => jump(Number(c.dataset.t))));
back.addEventListener("click", () => { back.hidden = true; tour.pause(); scrollTo({ top: from, behavior: calm ? "auto" : "smooth" }); });
new IntersectionObserver(([e]) => {                                           // the tour in view, or left
  if (e.isIntersecting) arrived = true; else if (arrived) back.hidden = true;  // scrolled away by hand: no longer needed
}, { threshold: 0.3 }).observe(document.getElementById("tour"));

// the header: the section in view lit in it; Download a filled button once the first screen is passed
const navs = [...document.querySelectorAll('.bar nav a[href^="#"]')];         // the in-page links
const where = new IntersectionObserver((seen) => seen.forEach((e) => {        // a section crossing the middle band
  if (!e.isIntersecting) return;                                               // only the one arriving
  navs.forEach((a) => { if (a.getAttribute("href") === `#${e.target.id}`) a.setAttribute("aria-current", "location");
    else a.removeAttribute("aria-current"); });                               // lit alone
}), { rootMargin: "-45% 0px -45% 0px" });                                      // the band across the middle
document.querySelectorAll("main > section, main > .run > section").forEach((x) => where.observe(x));  // every section
const bar = document.querySelector(".bar");                                    // the top bar
addEventListener("scroll", () => bar.classList.toggle("past", scrollY > hero.offsetHeight * 0.6), { passive: true });

const totop = document.getElementById("totop");                                // back to the top
addEventListener("scroll", () => totop.classList.toggle("shown", scrollY > innerHeight),  // shown past the first screen
  { passive: true });                                                          // never holds the scroll
totop.addEventListener("click", () => scrollTo({ top: 0, behavior: "smooth" }));  // all the way up

const foot = document.getElementById("foot");                                  // the footer bar
new IntersectionObserver(([e]) => {                                           // the page's bottom watched
  // shown once the notes' last block is mostly in view (the bottom reached); gone when you scroll back up
  foot.classList.toggle("shown", e.isIntersecting);                           // the bar shown
  totop.classList.toggle("lift", e.isIntersecting);                           // the top button lifted above it
}, { threshold: 0.6 }).observe(document.querySelector("#get .facts > :last-child"));  // the last block, mostly in view
