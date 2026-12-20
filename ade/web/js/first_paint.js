// The page's first paint in the app's window: the launch page's picture (`shell/launch.js`), drawn by the launch layer
// (`#launch`, launch.css). A classic script, loaded in the head right after launch.css: it runs before the body is
// parsed and so before the first paint. It reads the look the window was made with (`adeHost.kept`, `shell/preload.js`:
// the same object the launch page was built from) and sets the layer's variables on the root: the ground, the mark's
// dim and accent, the breath's phase from the wall clock (minus `Date.now()` modulo 2.4 s, as the launch page's), and
// the mark's size when a usable one is kept (the launch page's rule: the window's middle, at the kept size, else at the
// first start's; the place is launch.css's alone). Then `html[data-launch]`, which shows the layer. With no shell, or
// no three colours: nothing.
(() => {
  const kept = window.adeHost && window.adeHost.kept;                // the window's look, or none (a plain browser)
  const HEX = /^#[0-9a-fA-F]{6}$/;                                   // a colour as the shell keeps it
  if (!kept || ![kept.ground, kept.accent, kept.dim].every((c) => HEX.test(c || ""))) return;  // no layer
  const root = document.documentElement;                             // carries the variables and the switch
  const set = (name, value) => root.style.setProperty(name, value);  // one variable
  set("--launch-ground", kept.ground);                               // the launch page's ground
  set("--launch-dim", kept.dim);                                     // the mark's rest
  set("--launch-accent", kept.accent);                               // its lit square
  set("--launch-phase", `-${Date.now() % 2400}ms`);                  // the breath in the clock's phase
  const mark = kept.mark;                                            // the kept rectangle, or none
  const sized = Boolean(mark) && Number.isFinite(mark.size) && mark.size > 0;  // a size to draw at
  if (sized) set("--launch-size", `${mark.size}px`);                 // in the middle at that size (launch.css)
  root.setAttribute("data-launch", "");                              // the layer shows
})();
