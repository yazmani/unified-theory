Build a three-lane endless runner in three.js.

Contract:
- The runner (`player`) stays near the origin while the world comes toward it. Three lanes at x = -2, 0 and 2. The game starts in the middle lane as soon as the page loads: no start screen.
- The left and right arrow keys, and A and D, move one lane per press, with a quick slide that takes between 80 and 250 ms, not a jump. The runner cannot leave the three lanes.
- The space bar jumps: the runner rises at least 1.2 units and is back on the ground within a second.
- Obstacles (each named `obstacle`) appear far ahead in random lanes and come toward the runner, faster as the run goes on. The first one appears 6 seconds into a run. Low ones can be jumped. Touching one ends the run: everything stops and `<div id="gameover">` appears with the score. Enter starts a new run and hides it.
- The score is the distance covered. It grows all the time and is shown in `<div id="score">`.
- `window.game.state()` returns `{score, over, lane, player: {x, y, z}, obstacles: [{x, y, z, lane}]}`, with `lane` equal to -1, 0 or 1 (the lane the runner is in or sliding to) and positions in world units.
- `window.game.spawn(lane)` adds one low obstacle, one that a jump clears, in that lane at the distance where obstacles normally appear. The checking script uses it.
- A camera behind and above the runner, looking along the track. Ground with lane markings, fog that hides the far end of the track, lights and shadows.
