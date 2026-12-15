# Visual bench

Can a model draw, design and animate? Twelve tasks, each answered in **one request with one self-contained HTML
file**: no agent, no second try, no network. The pages are opened in headless Chrome and graded by scripted checks;
a gallery puts every model's screenshots side by side, because the checks say what works and not how it looks.

## Tasks

| Task | Family | The model has to | Checks |
|---|---|---|---|
| `svg-heron-unicycle` | svg | draw a heron riding a unicycle that makes physical sense: feet on the pedals, seat over the wheel | 16 |
| `svg-pencil-exploded` | svg | draw an exploded view of a pencil with labels and leaders that do not collide | 15 |
| `3d-lighthouse` | 3d | build a three.js night scene: a lighthouse, a moving sea, a beam that turns once in 6 s | 19 |
| `3d-desk-lamp` | 3d | build a desk lamp as a kinematic chain that a script poses, with a light that follows the shade | 22 |
| `sim-hexagon` | simulation | bounce 12 balls inside a turning hexagon without one escaping in 40 simulated seconds | 16 |
| `sim-orrery` | simulation | animate six planets whose periods follow Kepler's third law, with a moon, a slider and a pause | 18 |
| `shader-ocean` | shader | write one fragment shader of the ocean at sunset, deterministic for a given time | 14 |
| `shader-raymarch` | shader | ray-march a sphere, a box and a torus with soft shadows while the camera circles | 17 |
| `ui-landing` | design | design a landing page: sign-up form, pricing, FAQ, 390 px layout, dark mode, AA contrast | 21 |
| `ui-dashboard` | design | design a dashboard with hand-drawn SVG charts, a sortable table and figures computed from data | 19 |
| `game-dodge` | game | build an arcade game: steering, lives, a 1.5 s shield after a hit, game over, restart | 15 |
| `game-runner-3d` | game | build a three-lane runner in three.js: lane slides, a jump that clears an obstacle, a crash | 17 |

The prompts are in [`prompts/`](prompts/): a shared preamble, a note on loading three.js r187 for the three tasks
that use it, then the task. Each task states a contract (ids, class names, globals such as `window.sim`) that the
checks read; everything else is left to the model.

## Scoring

Every task has three or four built-in checks (`loads` without a script error, `self_contained` with no request to
another host, `not_blank`, and `moves` for animated tasks) and its own in [`checks/`](checks/), 209 in all. They
read the page the way a careful reviewer would: bounding boxes in the SVG, world matrices in the three.js scene,
the simulation's state after `sim.step()`, pixels of a shader frame, computed styles and contrast, and what happens
after real key presses, clicks, a 390 px viewport or a switch to dark mode.

A label's **score** is the share of checks passed, averaged over the 12 tasks. A missing or broken page fails every
check of its task. `all checks` counts the tasks with nothing failed.

What the checks cannot see is taste: whether the heron looks like a heron. Open the gallery for that.

## Run it

```sh
sh bench/visual/setup.sh        # once: Playwright in .venv, three.js r187 in .local/visual/vendor (needs Google Chrome, npm)

python3 -I bench/visual/run.py --url http://127.0.0.1:8000 --model local --label my-model
.venv/bin/python bench/visual/grade.py my-model
python3 -I bench/visual/gallery.py --serve      # http://127.0.0.1:8765/
```

`run.py` saves each page in `.local/visual/<label>/`; running it again asks only for the missing ones. `grade.py`
writes `results/visual/<label>.json` and the screenshots. To grade pages from another source (a cloud model, a
chat window), put them in `.local/visual/<label>/<task id>.html` and run `grade.py`.

Generated pages are untrusted code. They run in Chrome's sandbox with every request outside the local server
refused, and each task is graded in its own process with a time limit.

## Results

One run per label, 2026-12-14. `python3 tools/summarize.py visual` prints the per-family table from
[`results/visual/`](../../results/visual/).

| Label | Model | Score | All checks | Checks | Source written |
|---|---|---|---|---|---|
| `splash-swift-qwen4-iq3xxs` | Swift Qwen4-35B-A3B (GSQ-RCO IQ3_XXS) on Splash, the [fast setup](../../sprint/README.md)'s model | 98.3% | 9 of 12 | 205 of 209 | 114K characters |
| `claude-fable-5-2` | Claude Fable 5.2, as a frontier reference | 93.0% | 10 of 12 | 197 of 209 | 262K characters |

- **A 15.5 GB local model builds working pages in one shot.** All 12 load, animate and answer the keyboard; the two
  simulations, both SVG drawings and both games pass every check. The set took 86K output tokens and 12.4 minutes
  of request time, three requests at once.
- **Its four failed checks are about what the page looks like.** The desk lamp's light points away from the desk
  and the scene renders nearly black; the sunset sky has no blue overhead; the landing page's header links fall to
  1.3:1 contrast in dark mode.
- **The reference lost 11 of its 12 checks to one word.** Its ocean shader names a variable with a word GLSL
  reserves, so nothing compiles and the canvas stays blank. The other is a glow that washes out half of the
  lighthouse's night sky. Its pages were written in one attempt without being rendered, like the local model's.
- **The checks do not separate the two; the detail does.** The reference draws the heron with 159 shapes against
  71, the lighthouse with 104 meshes against 22, and the runner as a lit city of 320 meshes against 4 boxes on a
  road. Read the score as "does it work" and the gallery as "how good is it".

## Limits

- One run per label, at the server's default sampling: a few checks of difference is noise.
- Strong models pass nearly every check, so the score separates models that cannot build a working page from
  those that can, and no more. Ranking the ones that can takes the gallery.
- The contract makes pages checkable, and following a contract exactly is part of what is measured. A model that
  draws well but names a group differently loses those checks.
- Timing checks (a beam's period, a lane slide, a shield) allow 20–25% either way and ran on an M5 Pro; on a much
  slower GPU the two shader tasks' `smooth` check would fail for every model.
