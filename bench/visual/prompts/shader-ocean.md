Write a full-window fragment shader in raw WebGL, with no library: the open ocean at sunset.

Contract:
- One `<canvas id="gl">` that fills the window, drawn by a single fragment shader over a full-screen triangle or quad.
- The shader declares `uniform float u_time` (seconds), `uniform vec2 u_resolution` (pixels) and `uniform vec2 u_mouse` (pixels), and uses all three. Moving the mouse sideways turns the view.
- The picture: the horizon near the middle of the window; a sky graded from deep blue overhead to orange at the horizon, with a low sun that is in view when the page opens; water with waves built from several octaves that move with time; the sun's reflection glittering on the water; haze toward the horizon.
- It animates continuously with `requestAnimationFrame` and holds 30 frames per second or better at 1280 × 800.
- `window.shader = { pause(), resume(), setTime(t) }`. `setTime(t)` pauses and draws one frame for time `t` before it returns. The same `t` and mouse position always give the same image.
