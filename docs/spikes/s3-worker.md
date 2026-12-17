# S3 · Rendering a selected click

## Question

Can a warm Python worker give the canvas a real Manim frame and accurate selection bounds at any click within 1,500 ms, without generating a movie?

## Method

On macOS arm64 I used the uv environment in `spikes/worker/python` (Python 3.12, Manim CE 0.22.1) and system TeX. I set `PYTHONPATH=spikes/worker/python` and launched `spikes/worker/python/.venv/bin/python -m scenima_spike.worker` from the workspace root. I timed process launch through the first step 0 reply for `Probe` in `tests/risk-spikes/fixtures/worker_slide.py`. I then requested steps 0, 1 and 2 five times each in that order, using the same process. Warm timings use the worker's monotonic clock from loading the slide through PNG encoding, writing and bounds collection. They exclude transport.

Each request reads the file again, builds fresh objects and applies each verb's final effect up to the next click boundary. Show and hide change an ordered collection. Move shifts the geometry even when hidden. Manim's Cairo camera captures the visible objects once at 1920 × 1080. This path never opens a movie writer. The worker keeps Manim loaded and reuses a temporary media directory for TeX and text caches.

For every Mobject attribute recorded after `objects()`, I used Manim's upper-left corner, width and height after replay. The camera spans 19.2 × 10.8 units. A corner (u, v) maps to (960 + 100u, 540 − 100v) px. Dimensions scale by 100. For Text and MathTex this measures the assembled glyph geometry, excluding stroke expansion. Size sets Manim's font size. I independently checked the PNG with Pillow by taking the nonblack RGB bounding box in each object's separate region and adding back the crop offset.

## Results

Cold start through the first frame took **2,625 ms** in one run, including 657 ms inside the render call. Even step 0 constructs the initially hidden formula and pays for TeX.

| Step | Warm median of 5 | Warm maximum | Visible objects |
| --- | ---: | ---: | --- |
| 0 | 35.1 ms | 36.4 ms | panel, title |
| 1 | 39.9 ms | 61.6 ms | panel, title, equation |
| 2 | 38.2 ms | 41.6 ms | panel, equation |

The panel matched the expected geometry and pixels exactly. Its 400 × 200 px rectangle moved from (760, 440) to (960, 340) and stayed there through step 2.

| Step 1 object | Top left in both measurements | Geometry in px | Ink in px |
| --- | --- | --- | --- |
| Title | (120, 100) | 226.65 × 46.33 | 227 × 47 |
| Equation | (120, 300) | 197.63 × 39.85 | 198 × 40 |

Each glyph group's dimensions differed from the raster by less than one pixel. The title still had bounds after it disappeared. A missing class returned an error and the next valid render succeeded.

## Verdict

Holds for the three verbs and the measured fixture. All 15 warm frames finished within 62 ms. This sample covers repeated formulas and simple geometry. New TeX, complex scenes and long scripts need separate measurements.

## Consequences for the design

Start a worker before the first canvas request and reuse it across edits. Keep the trust check outside the worker because loading a slide executes Python. Cache drag previews so pointer motion can stay smooth even when a render takes several display frames.

The full language needs a shared execution path for previews and clips. It must preserve object identity through replacement transforms, named formula parts and carry-over, and handle animation cleanup and time-dependent updaters. Compare those endpoints against actual clip frames. Geometry suffices for rectangular handles, but overlapping, hollow or clipped shapes may need hit masks for picking.
