# risk-spikes checks

Protected acceptance for the risk-spikes milestone (`.milestone/plan.toml`). Each check runs the real spike tool,
or a fake from `fakes/` when its environment variable overrides the command (`SPIKE_READER`, `SPIKE_WORKER`,
`SPIKE_WORKER_RUST`, `SPIKE_DECODE_BENCH`, `SPIKE_DECODE_PLAY`, `SPIKE_EDITOR_TEST`, `SPIKE_EDITOR_BIN`,
`SPIKE_EDITOR_MANIFEST`, `SPIKE_FINDINGS`);
`negative_controls.sh` uses the fakes to show every check rejects bad output.

## S1 tiers

The reader puts every counted statement of a slide in one tier:

| Tier | Meaning in the GUI | Example |
|---|---|---|
| 1 | fully editable: vocabulary with literal arguments | `look(self.a, at=(120, 230), color=ORANGE)` |
| 2 | editable as a relation, or shown read-only: vocabulary with a computed argument | `look(self.b, at=(self.a.right + 12, 300))` |
| 3 | locked block: anything else | `self.e = forecast_pair(RED, at=(960, 238))` |

The exact rules are in the `reader` task of `.milestone/plan.toml`; the vocabulary is `vocabulary.toml`; the labelled
fixtures in `fixtures/` are the ground truth. Corpora: `tests/fixtures/defense` (the owner's thesis defense deck) and
`tests/fixtures/manim-gallery` (Manim CE examples, the raw-Manim baseline).
