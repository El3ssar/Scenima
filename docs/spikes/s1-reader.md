# S1 · How much slide code can the GUI edit?

## Question

Can the GUI recognize at least 70% of statements in the thesis defense deck using the proposed slide vocabulary? How much does that coverage change for raw Manim?

## Method

The Rust reader parses Python with tree-sitter-python without executing slides. It uses the two tables in `tests/risk-spikes/vocabulary.toml`. Both labelled fixtures matched, including the names of locked constructs.

Each direct statement in a scoped class method counts once, excluding docstrings and `pass`. A loop counts once regardless of its body or iteration count. Tier 1 requires literal arguments throughout a vocabulary call. Tier 2 recognizes the statement but contains a computation, which may require a read-only field. Tier 3 locks the statement as code. The measure weights statements equally, so it cannot estimate the share of visible objects or editing time covered.

Run from the workspace root.

```sh
cargo run -q --release -p spike-reader -- summary --lang deck --vocab tests/risk-spikes/vocabulary.toml tests/fixtures/defense/slides
cargo run -q --release -p spike-reader -- summary --lang manim --vocab tests/risk-spikes/vocabulary.toml tests/fixtures/manim-gallery
```

## Results

| Corpus | Tier 1 | Tier 2 | Tier 3 | Tiers 1 + 2 |
| --- | ---: | ---: | ---: | ---: |
| Defense deck | 61.47% | 14.23% | 24.30% | 75.70% |
| Manim gallery | 46.87% | 10.08% | 43.05% | 56.95% |

Defense deck

```json
{"language":"deck","files":60,"statements":1609,"tier1":989,"tier2":229,"tier3":391,"locked":{"GateLimit":1,"ReferencePanels":1,"SimpleNamespace":8,"accent_label":2,"around_bar":1,"assign":95,"axis_label":7,"black_box_reservoir":1,"bound_mark":1,"cd_map":2,"cd_panels":1,"cd_profile":1,"cd_trials":1,"centre_line":2,"centred":4,"chaos_paper":2,"construction":3,"convergence_panels":1,"copy":2,"curve":1,"cycle_activity":2,"cycle_network":1,"data_bar":1,"dendrocycle_graph":1,"dict":5,"distance_graph":2,"driven_esn":1,"envelope":1,"error_gradient":1,"error_profiles":1,"esn_network":2,"esn_panel":6,"esn_training":1,"exceedance":1,"exceedance_graph":1,"follow":1,"for":30,"forecast_pair":1,"fraction_bar":1,"gate_graph":1,"group":19,"join":3,"largest":1,"legend_band":1,"legend_ring":1,"linear_estimates":1,"marker":1,"move_to":3,"one_by_one":1,"one_step":1,"paint":1,"parts":2,"pill":1,"place":1,"place_heads":1,"place_key":1,"place_line":2,"ridge_sweep":1,"ripple_tank":1,"rnn":1,"rnn_gradient":2,"rotate":4,"run_code":1,"sagitta_start":2,"same_bottom_left":1,"sample_labels":1,"saturation_cartoon":1,"scale":1,"search_loop":1,"set_opacity":1,"set_z_index":8,"share_bars":1,"shift":2,"soft_arm":1,"source_line":1,"spread_graph":1,"start_under":4,"steps":1,"strike_through":2,"synchronisation_graph":1,"synchronisation_table":1,"to_small":1,"triangle":1,"triplet_drawing":1,"triplet_labels":1,"tuple-assign":99,"two_networks":1,"value":5,"whole_arc":1,"x":1}}
```

Manim gallery

```json
{"language":"manim","files":28,"statements":367,"tier1":172,"tier2":37,"tier3":158,"locked":{"Angle":1,"Axes":6,"BackgroundRectangle":1,"Brace":2,"DecimalNumber":1,"Difference":1,"Exclusion":1,"ImageMobject":1,"Intersection":1,"NumberPlane":3,"Surface":2,"SurroundingRectangle":3,"ThreeDAxes":5,"Triangle":3,"Union":1,"UpdateFromFunc":1,"VMobject":1,"ValueTracker":5,"activate_zooming":1,"add_fixed_in_frame_mobjects":1,"add_foreground_mobject":1,"add_updater":14,"always_redraw":1,"argmin":1,"arrange":5,"assign":23,"begin_3dillusion_camera_rotation":1,"begin_ambient_camera_rotation":1,"copy":1,"flip":1,"function_definition":7,"get_area":1,"get_axis_labels":4,"get_graph_label":3,"get_riemann_rectangles":1,"get_tex":1,"get_text":1,"get_vertical_line":3,"linspace":1,"move_camera":1,"move_dot_and_draw_curve":1,"move_to":3,"next_to":1,"plot":7,"plot_line_graph":1,"prepare_for_nonlinear_transform":2,"remove_updater":3,"rotate":2,"save_state":1,"scale":1,"set":1,"set_camera_orientation":5,"set_fill_by_checkerboard":1,"set_points_as_corners":1,"set_style":1,"set_z_index":1,"shift":4,"show_axis":1,"show_circle":1,"stop_3dillusion_camera_rotation":1,"stop_ambient_camera_rotation":1,"to_corner":3,"tuple-assign":1,"uint8":1}}
```

### Fifteen most common locked constructs in the defense deck

Ties are ordered alphabetically.

| Construct | Count | Recommendation |
| --- | ---: | --- |
| `tuple-assign` | 99 | Add vocabulary for parallel bindings when each target has a corresponding independent constructor. |
| `assign` | 95 | Keep general assignments in code because subsequent expressions may depend on their values. |
| `for` | 30 | Keep loops in code because one edit could affect every iteration. |
| `group` | 19 | Add grouping to the vocabulary so the canvas can select and transform members together. |
| `SimpleNamespace` | 8 | Keep in code because attribute collections need no visual representation. |
| `set_z_index` | 8 | Add layer order to the vocabulary as an inspector property. |
| `axis_label` | 7 | Put axis labels in a plot extension that understands axis coordinates. |
| `esn_panel` | 6 | Use a network panel extension with typed heading, plot and symbol parameters. |
| `dict` | 5 | Keep shared option dictionaries in code to preserve reuse across calls. |
| `value` | 5 | Add scalar trackers to the vocabulary so the timeline can expose the starting value for `run`. |
| `centred` | 4 | Add a vocabulary relation for centring lines with fixed spacing. |
| `rotate` | 4 | Add angle and pivot to the transform vocabulary. |
| `start_under` | 4 | Add a vocabulary relation aligning a left edge to a named formula piece. |
| `construction` | 3 | Use a geometry extension for the sagitta construction and its labels. |
| `join` | 3 | Keep joins in code until their inputs and effects have a shared visual meaning. |

## Verdict

Holds. The reader recognizes 1,218 of 1,609 defense statements, clearing the 70% threshold by 5.70 percentage points. Only 989 qualify for full editing. The gallery trails the deck by 18.75 percentage points in combined coverage, so the result supports D1 for this structured deck. The two corpora use different vocabularies and examples, which limits generalization.

## Consequences for the design

Keep the four slide methods and show computed arguments explicitly in the inspector. Preserve the expression when a user edits a neighboring literal. Test that patching a duration leaves a computed position intact.

Start with assignment handling. Tuple targets and other assignments account for 194 of 391 locks. Inspect parallel bindings before adding support and preserve evaluation order and unpacking semantics. Keep arbitrary Python blocks intact. Use D15 extensions for domain drawings, beginning with repeated plots and network panels.
