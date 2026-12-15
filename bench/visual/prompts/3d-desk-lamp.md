Build a three.js scene: an articulated desk lamp standing on a desk, which a script can pose.

Contract:
- Named objects: `desk` (its top surface is at y = 0), a `mug` and a `book` resting on the desk, and a group `lamp`.
- The lamp holds a `base` that rests on the desk, and a chain of three moving links: `lower-arm` → `upper-arm` → `head`. Each link is a descendant of the one before it and turns about the joint where the two meet: the origin of `lower-arm` is the shoulder joint on the base, the origin of `upper-arm` is the elbow at the far end of the lower arm, the origin of `head` is the far end of the upper arm. Each arm is at least four times as long as it is thick.
- `head` is the shade. It holds a `SpotLight` named `lamp-light` that shines the way the shade points, also after the head tilts, and casts shadows.
- `window.lamp.pose(shoulder, elbow, tilt)` sets the three joint angles in degrees. All three joints turn in the same vertical plane. `pose(0, 0, 0)` is the lamp standing straight up: both arms vertical, one above the other, the head on top. `shoulder` leans the lower arm away from vertical, `elbow` bends the upper arm relative to the lower arm, `tilt` turns the head relative to the upper arm.
- `window.lamp.toggle()` switches the light and returns the new state (`true` is on). `window.lamp.on` reads the state. A click on the head toggles it too. The lamp starts on.
- The page opens in a pose where the head hangs over the desk and the light falls on the desk.
- Shadows are on: the mug and the book cast them, the desk receives them. The room is dim and the lamp is warm.
- `OrbitControls`. At the start the camera frames the whole lamp.
