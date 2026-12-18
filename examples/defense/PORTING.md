# The defense slides in Scenima

## Sources

ZeroInput and Optima are the classes from the defense deck’s slides/part1.py
and slides/part4.py. Each now has its own file. The class bodies, including
the illustrative activity, timings, spoken text, bridge and unspoken notes,
are unchanged. Imports use scenima and lib. The manifest supplies slide
identity and order, so the chapter registrations and unrelated slides are
absent. Paths mentioned in the original notes refer to the original deck.

* In lib/drawings, cycle_activity, cycle_network, nodes and place_line have
  redirected imports. graph combines the drawing primitives and colours
  from part1_transients/figures/graph.py and common.py. The recurrent edge
  colour resolves directly to MUTED. The hand-built network already gives
  the roles, so the networkx classifier, role lookup and data path are unused
  and omitted. verbs re-exports the two drawing verbs now in Scenima.
* The five campaign CSVs are byte copies. lib/campaign.py looks up their
  directory with asset(). Optima still computes its medians from the top
  tenth of trials, using the same functions as the figure.
* In lib/figures, marginals and mpl_common redirect imports into lib.
  figstyle retains the deck’s matplotlib settings, font registration and
  new_fig. Scenima handles saving, so the standalone output, movie and
  log tick utilities and their imports are omitted. The separate HPO Manim
  style module is unnecessary for these matplotlib panels.
* theme.toml flattens the deck’s palette and names the body font BODY.
  lib/style.py rebuilds the section, system and plotting palettes and FONT
  alias from those tokens. Section labels, unused slide style aliases,
  colour maps and Keynote font variants are omitted.

## Rendering

The package splits stage.py into objects, layout, verbs, stage and render.
It keeps named MathTex parts, text sizing, anchors, right_of, fractional
play timing, pauses, click stretching and the 0.225 s settling time.
show, hide, restyle and reshape use the original Manim animations.
shrink_away and show_one_by_one come from slides/drawings/verbs.py.
Only the supporting commands for these slides are included. Invalid
scripts raise errors that the worker can return to the caller.
Notes use the original paragraph and tail formatting without talk timers.

manim_base keeps the 100 px unit, typography and axes. The origin moves
from (960, 585) to (960, 540) for the full frame. equations keeps the
LaTeX preamble and defines colours from available theme tokens. Text uses
the theme family. Manim draws the title and settings at the deck header
coordinates, so glyph metrics can differ from Keynote. There are no tags,
footers, rings, dividers, blocks, separate PDF equations or AppleScript.

add and remove are instantaneous scene edits like show_now and hide_now.
Plots are ImageMobjects anchored at the top left. The worker calls the
figure function in process and caches a transparent 200 dpi PNG by script,
arguments, library, theme and asset contents within the runtime. This
replaces the deck’s subprocess and pixel index.

A still finishes animations directly. For clips the same scene samples
each step at 30 fps and streams frames through PyAV, including the exact
settled endpoint. A dissolve blends the previous picture into the incoming
one before motion. A static cut takes one frame. Draft uses half resolution.
There is no intermediate video or separate player transition.
