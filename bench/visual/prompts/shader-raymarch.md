Write a full-window fragment shader in raw WebGL, with no library, that ray-marches a small still life built from signed distance functions.

Contract:
- One `<canvas id="gl">` that fills the window, drawn by a single fragment shader over a full-screen triangle or quad.
- The scene: a sphere, a rounded box and a torus on a checkered floor, each a different colour. The sphere and the box touch and melt into each other through a smooth minimum. A sky gradient behind them.
- Lighting: one key light with soft shadows, ambient occlusion, a specular highlight, and fog with distance.
- The camera circles the scene, one turn every 20 seconds, always looking at it.
- The shader declares `uniform float u_time` (seconds), `uniform vec2 u_resolution` (pixels) and `uniform vec2 u_mouse` (pixels), and uses all three. The mouse's height raises and lowers the camera.
- It animates continuously with `requestAnimationFrame` and holds 30 frames per second or better at 1280 × 800.
- `window.shader = { pause(), resume(), setTime(t) }`. `setTime(t)` pauses and draws one frame for time `t` before it returns. The same `t` and mouse position always give the same image.
