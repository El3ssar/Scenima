"""S1 acceptance: the reader's tiers match the hand-labelled fixtures, and the findings quote its real summaries."""
import json
import re

import sys as _sys  # noqa: E402
from pathlib import Path as _Path  # noqa: E402

_sys.path.insert(0, str(_Path(__file__).resolve().parent))
from common import ROOT, command, fail, findings, json_blocks, run

READER = command("SPIKE_READER", ["cargo", "run", "-q", "--release", "-p", "spike-reader", "--"])
VOCAB = "tests/risk-spikes/vocabulary.toml"
FIXTURES = {"deck": "tests/risk-spikes/fixtures/tiers_deck.py", "manim": "tests/risk-spikes/fixtures/tiers_manim.py"}
CORPORA = {"deck": ("tests/fixtures/defense/slides", 1300, 1900), "manim": ("tests/fixtures/manim-gallery", 150, 1000)}

for lang, fixture in FIXTURES.items():
    expected = {}
    for number, line in enumerate((ROOT / fixture).read_text(encoding="utf-8").splitlines(), 1):
        if m := re.search(r"# expect: ([123])(?: (\S+))?\s*$", line):
            expected[number] = (int(m.group(1)), m.group(2))
    got = {}
    for raw in run([*READER, "statements", "--lang", lang, "--vocab", VOCAB, fixture]).splitlines():
        if raw.strip():
            row = json.loads(raw)
            if not {"file", "line", "tier", "construct"} <= row.keys():
                fail(f"statement row lacks fields: {row}")
            got[row["line"]] = (row["tier"], row["construct"] if row["tier"] == 3 else None)
    if got != expected:
        diff = sorted(set(got.items()) ^ set(expected.items()))
        fail(f"{fixture}: tiers or locked constructs differ from the labels at (line, (tier, construct)): {diff}")
    print(f"ok: {lang} fixture, {len(expected)} labelled statements")

summaries = {}
for lang, (corpus, low, high) in CORPORA.items():
    s = json.loads(run([*READER, "summary", "--lang", lang, "--vocab", VOCAB, corpus]))
    keys = {"language", "files", "statements", "tier1", "tier2", "tier3", "locked"}
    if set(s) != keys:
        fail(f"{lang} summary keys {sorted(s)} != {sorted(keys)}")
    if s["language"] != lang or s["tier1"] + s["tier2"] + s["tier3"] != s["statements"]:
        fail(f"{lang} summary is inconsistent: {s}")
    if not low <= s["statements"] <= high:
        fail(f"{lang} corpus: {s['statements']} statements, expected between {low} and {high}")
    if sum(s["locked"].values()) != s["tier3"]:
        fail(f"{lang} corpus: locked constructs do not add up to tier3")
    summaries[lang] = s
    print(f"ok: {lang} corpus {s['statements']} statements: {s['tier1']} / {s['tier2']} / {s['tier3']}")

text = findings("docs/spikes/s1-reader.md", must_mention=["tier"])
blocks = json_blocks(text)
for lang, s in summaries.items():
    if s not in blocks:
        fail(f"s1-reader.md must quote the exact {lang} summary as a ```json block")
print("reader ok")
