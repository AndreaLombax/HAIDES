// The notice's sound as data: one soft, dark wooden tap («Wood soft, dark»), in two forms. `ready` (a session ended
// its turn) is one tap on E4 with two quieter, faster-dying partials above it and a short knock of low noise under the
// strike; `needs` (a session waits for you) is the same tap, then a softer one a minor third above. Each form passes
// through a gentle low-pass, so that nothing sharp is left, and is levelled to one loudness by its `gain`; the page
// plays it `trimDb` under that. `js/notice_sound` builds the Web Audio graph from these numbers: every number of the
// sound is here and nowhere else. Times are in milliseconds, gains are linear, `hz` is a frequency; a low-pass `q` is
// in dB, as the Web Audio API reads it for that type of filter (−3.0103 dB gives the flat Butterworth response). An
// envelope rises over `attack` along a raised cosine, decays with the time constant `decay`, and fades to exactly zero
// over its last `release`.
export const POP = {
  trimDb: -6,                                                        // the level played, under the levelled forms
  curveRate: 2000,                                                   // envelope points per second
  forms: {                                                           // the two forms
    ready: {                                                         // a session ended its turn: one tap
      ms: 520,                                                       // the form's length
      gain: 0.22261,                                                 // the output gain that levels it
      lowpass: [{ hz: 1200, q: -3.0103 }],                           // the whole form through this, in series
      tones: [                                                       // sine partials: the bar's modes
        { hz: 329.63, at: 0, peak: 1, attack: 6, decay: 150, length: 500, release: 80 },  // the home note
        { hz: 847.1491, at: 0, peak: 0.08, attack: 6, decay: 45, length: 500, release: 80 },  // its second mode
        { hz: 1318.52, at: 0, peak: 0.05, attack: 6, decay: 30, length: 500, release: 80 },  // its third mode
      ],
      noises: [                                                      // the knock: seeded noise through a low-pass
        { at: 0, seed: 31, hz: 600, q: -3.0103, peak: 0.32, attack: 5, decay: 10, length: 45, release: 15 },  // the tap's
      ],
    },
    needs: {                                                         // a session waits for you: two taps
      ms: 640,                                                       // the form's length
      gain: 0.17341,                                                 // the output gain that levels it
      lowpass: [{ hz: 1200, q: -3.0103 }],                           // the whole form through this, in series
      tones: [                                                       // the first tap, then the second
        { hz: 329.63, at: 0, peak: 1, attack: 6, decay: 150, length: 500, release: 80 },  // the home note
        { hz: 847.1491, at: 0, peak: 0.08, attack: 6, decay: 45, length: 500, release: 80 },  // its second mode
        { hz: 1318.52, at: 0, peak: 0.05, attack: 6, decay: 30, length: 500, release: 80 },  // its third mode
        { hz: 392, at: 120, peak: 0.8, attack: 6, decay: 150, length: 500, release: 80 },  // a minor third above, softer
        { hz: 1007.44, at: 120, peak: 0.064, attack: 6, decay: 45, length: 500, release: 80 },  // its second mode
        { hz: 1568, at: 120, peak: 0.04, attack: 6, decay: 30, length: 500, release: 80 },  // its third mode
      ],
      noises: [                                                      // a knock under each tap
        { at: 0, seed: 31, hz: 600, q: -3.0103, peak: 0.32, attack: 5, decay: 10, length: 45, release: 15 },  // the first
        { at: 120, seed: 32, hz: 600, q: -3.0103, peak: 0.256, attack: 5, decay: 10, length: 45, release: 15 },  // second
      ],
    },
  },
};
