Build a small arcade game on a 2D canvas: steer a boat at the bottom of the screen and dodge the rocks that fall from the top.

Contract:
- One `<canvas id="game">` that fills the window. The game starts as soon as the page loads: no start screen.
- The left and right arrow keys, and A and D, move the boat sideways while held, at about 500 px per second. The boat cannot leave the canvas.
- Rocks of different sizes fall straight down from above the top edge, at 250 px per second at the start, then faster and more often as the score grows. Each rock that leaves the bottom scores a point.
- Three lives. A rock that hits the boat is removed and costs one life, and the boat then blinks and cannot be hit for 1.5 seconds. With no life left the game is over: everything stops, an overlay reads `Game over` with the score, and Enter starts a new game.
- The score and the lives are drawn on the canvas.
- `window.game.state()` returns the live state in canvas CSS pixels: `{score, lives, over, player: {x, y, w, h}, rocks: [{x, y, r}]}`, where `x, y` is the centre of the boat or rock.
- `window.game.spawn(x)` drops one more rock of ordinary size from the top at horizontal position `x`. The checking script uses it.

Give it some life: a drawn boat and rocks instead of plain boxes, water, a splash or a shake when the boat is hit.
