Build a three.js scene: a lighthouse on a small rocky island by night, its beam sweeping over a moving sea.

Contract:
- Named objects: `sea` (its surface is at y = 0), `island`, `stars`, and a group `lighthouse` that holds `tower`, `gallery` (the balcony ring), `lantern` (the lamp room) and `roof`, stacked in that order from the bottom up.
- The tower is at least three times as tall as it is wide. It stands on the island, above the water.
- `beam` is a group at the lantern that holds a `SpotLight` (and, if you like, a translucent cone that shows the beam). The group turns about the vertical axis at a steady rate, one turn every 6 seconds, timed with a clock and not counted in frames. The light sweeps round with it.
- The sea moves: animate its vertices or its shader.
- Shadows are on: the spot light casts them, the lighthouse casts them, the island receives them.
- It is night: a dark sky, at least 100 stars, and enough moonlight or ambient light to read the shapes.
- `OrbitControls` on the camera. At the start the camera frames the whole lighthouse, which fills at least a third of the window's height.
