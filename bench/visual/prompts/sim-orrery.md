Build a canvas 2D orrery: a toy solar system seen from above.

Contract:
- One `<canvas id="stage">` that fills the window, with the sun at its centre.
- Six planets on circular orbits, all turning counter-clockwise on screen, each with its own size and colour. The orbits are drawn as thin rings and fit inside the window. Planet 3, counting outward, has a moon that circles it. Planet 6 has rings. Each planet has a name of your invention written next to it and leaves a short fading trail.
- Periods follow Kepler's third law: a planet's period is proportional to its orbit radius to the power 1.5. The innermost planet takes 4 seconds per orbit at speed 1.
- `window.sim.bodies` is the live state in canvas CSS pixels: an array of `{name, x, y, r, parent}` holding the sun (`parent: null`), the six planets (`parent` is the sun's name) and the moon (`parent` is its planet's name).
- `sim.speed` is a multiplier that can be read and written, 1 at the start. `sim.paused` is a boolean. `sim.step(seconds)` advances the model by `seconds × sim.speed`, synchronously, whether or not it is paused.
- Controls on the page: `<input type="range" id="speed" min="0" max="10" step="0.1">`, tied to `sim.speed` in both directions, and `<button id="pause">`, which toggles the pause and reads `Pause` while running and `Play` while paused.
