// The terminals' shared look, read by the session's widget (`js/terminal`) and the shells' (`js/shell_widget`): the
// height of a row as a factor of the font's (task p9c2e1, the person: «the claude usage bars are too close to the auto
// mode label and other things»: Claude Code's own rows, drawn with no air between them at xterm's 1.0). The WebGL
// renderer (`js/gpu`) draws the box-drawing characters as glyphs of its own that fill the taller cell, so boxes stay
// joined; fewer rows fit a pane. A leaf: no import.
export const LINE_HEIGHT = 1.15;                                     // a row: 1.15 times the font's own height
