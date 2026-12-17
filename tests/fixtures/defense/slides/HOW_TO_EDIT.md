# How to edit a slide

Every slide is a class in `slides/<section>.py`. Select a slide in Keynote and run `talk.py where`: it opens its code.

```python
class BoundToStep(Slide):
    title = "From an error bound to the step"     # also: settings, skip, transition, transition_seconds

    def objects(self):                            # WHAT is on the slide
        self.result = formula(s="s", eq="=", ...)

    def layout(self):                             # SIZE, COLOUR, PLACE
        look(self.result, size=42, at=(1060, 380), color=ORANGE)

    def script(self):                             # WHAT HAPPENS, in order
        self.start(seconds=2.9, autoplay=False)   # the first page: length of its video, how it starts
        self.play(show(self.result, time=0.5))

        self.click("largest", seconds=1.8, autoplay=False)    # the next press (a Keynote page of its own)
        self.play(...)

    def speaker_notes(self):                      # WHAT YOU SAY, by click name
        self.notes(start="...", largest="...")
```

For `talk.py` this slide is `bound_to_step`, and the click `bound_to_step:largest`.

## `self.start(...)` and `self.click("name", ...)`

| Option | It does |
|---|---|
| `seconds=4` | the video lasts 4 s in total. The times inside are scaled to it, so they act as proportions. `seconds=None` (or nothing): it lasts what they add up to |
| `autoplay=True` | the video starts by itself when its page appears; `False`: it waits for a press |
| `loop=True` | repeats until the next press |
| `transition="dissolve"`, `transition_seconds=0.6` | how this page comes in (`None`: no cut between videos) |

It works for animations and for movies. If you change a `time=` inside and the total should follow it, set
`seconds=None` (not for `play_movie`, which needs a number). The build tells you when the times inside and `seconds` differ.

## Inside a click

| Write | It does |
|---|---|
| `self.play(a, b, c)` | one moment: everything in it starts together |
| `self.play(2, a, b)` | the same, lasting 2 s; the times inside are then fractions of it (0.5 = half) |
| `self.pause(0.5)` | stays still for half a second |
| `self.show_now(x)` / `self.hide_now(x)` | x appears / disappears at once, without animation |
| `self.add(x)` / `self.remove(x)` | the same for native Keynote items: `label`, `plot`, `image`, `card`, `bullets`, `equation` |
| `self.hold_end(0.5)` | the last frame stays 0.5 s |
| `self.play_movie("figures/butterfly.py", at=, w=)` | the video of this click is drawn by that script (matplotlib) in `sections/<section>/`, and drawn again when the script or `seconds` changes |
| `self.clear_video()` | no video on the slide from this click on |
| `self.advance_after(3)` | goes on by itself after 3 s |
| `self.run_code(f)` | calls f(scene) (rarely needed) |

## Plots

`plot("figures/dt_regimes.py")`, in `objects`, is a picture drawn by that script in `sections/<section>/` (Cmd+click on its
name opens it). The script has a function `draw()` that returns a matplotlib figure; the figure is drawn again whenever the
script changes. `plot("figures/gaps.py", "vpt")` calls the function `vpt()` instead, and other options go to the function:
`plot("figures/marginals.py", rows=2)` calls `draw(rows=2)`. Place it with `look` and show it with `self.add`.
`talk.py preview regimes` opens the plots of a slide without videos.

## Inside `self.play`

All take `time=` (how long) and `after=` (how long it waits first).

| Write | It does |
|---|---|
| `show(x)` / `hide(x)` | fades in / out (`rise=20` while it moves up, `scale=0.4` while it grows) |
| `write(x)` / `draw(x)` / `grow(x)` | a formula is written / a curve is traced / bars grow |
| `move(x, dx=, dy=)` | moves |
| `restyle(x, color=, scale=)` | changes colour or size |
| `morph(a, b)` | formula a becomes formula b; pieces with the same name travel, the rest fade (`keep=True`: a stays) |
| `reshape(a, b)` | shape a deforms into shape b (`arc=`: along an arc) |
| `into(a, b)` | a takes the shape of b, and is still called a afterwards |
| `swap(a, b)` | cross-fade from a to b while moving |
| `run(self.t, 5)` | the value t goes to 5; everything made with `redrawn(lambda: ...)` from t follows |
| `each_frame(x, f)` / `custom(f)` | your own Manim code |

## Places

`look(item, size=, color=, at=(x, y))`, in px on 1920 x 1080; `anchor="center"` puts its middle there. The shape of a
tailored drawing (a network, a plot that becomes another) is in `slides/drawings/`; its place and size are in `objects`.

## Updating Keynote

| Command | When |
|---|---|
| `talk.py` (Cmd+Shift+B) | after an edit: changed slides are made out of sight and swapped in; the page you look at stays |
| `talk.py preview bound_to_step:largest` | plays a click without Keynote |
| `talk.py --draft` | quick low-resolution videos |
| `talk.py list` | pages, lines of code and seconds of every video |
| `talk.py finish` | once, at the end: progress rings and running times of all slides |
