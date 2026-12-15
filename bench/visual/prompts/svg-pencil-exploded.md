Draw an exploded-view diagram of a wooden pencil, as one inline `<svg id="art" viewBox="0 0 1280 800">` that fills the window: the kind of plate a manufacturer prints in a catalogue.

Contract:
- Five parts lie on one horizontal axis, pulled apart so that there is a clear gap between neighbours. From left to right: eraser, ferrule (the metal band), barrel, collar (the sharpened wood cone) and tip (the graphite point). Each is a `<g class="part" data-part="…">` with `data-part` set to `eraser`, `ferrule`, `barrel`, `collar` or `tip`.
- Every part has a label, `<text class="label" data-part="…">`, placed clear of the drawing, and a leader, `<line class="leader" data-part="…">`, that starts inside its part and ends next to its label.
- Labels are set at 14 px or larger, do not overlap each other, and do not cover any part.
- A heading `<text id="title">Anatomy of a pencil</text>` above the drawing, larger than the labels.
- Plausible proportions: the barrel is by far the longest part, the collar tapers toward the tip, the tip is the smallest part.

Make it a clean technical illustration: consistent line weights, shading that makes the barrel read as a solid stick, a restrained palette.
