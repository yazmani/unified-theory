Build a canvas 2D physics toy: balls bouncing inside a slowly turning hexagon.

Contract:
- One `<canvas id="stage">` that fills the window. A regular hexagon, centred in the window, 300 px from centre to corner, turns steadily: one turn every 12 seconds.
- 12 balls start inside it, with radii from 10 to 22 px and different colours. Gravity pulls them down. They bounce off the moving walls and off each other, and lose a little energy at each bounce. A ball never leaves the hexagon and balls never sink into each other.
- `window.sim` exposes the live state in canvas CSS pixels: `sim.balls` is an array of `{x, y, vx, vy, r}`; `sim.hexagon` is `{cx, cy, radius, angle}`, with `angle` in radians, the direction from the centre to one corner; `sim.paused` is a boolean.
- `sim.step(n)` advances the simulation by `n` fixed steps of 1/120 s, synchronously, whether or not it is paused. The animation loop uses the same fixed step, so the physics does not depend on the frame rate.
- The space bar pauses and resumes. A click inside the hexagon adds a ball there, up to 40 balls.

Draw it well: the hexagon's edges, shaded balls, a short motion trail or a soft shadow.
