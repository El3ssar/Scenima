#!/bin/sh
# Negative controls: each risk-spikes check must reject bad output and accept good output.
# The tools under test are replaced by fakes (tests/risk-spikes/fakes), so this runs before any spike exists.
set -eu
root=$(pwd)
here="$root/tests/risk-spikes"
py="sh $root/tests/foundation/py.sh"
vpy="$root/spikes/worker/python/.venv/bin/python"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

doc() {  # doc FILE VERDICT EXTRA...: a findings document with every heading
    file=$1; verdict=$2; shift 2
    { printf '# Spike\n\n## Question\nq\n\n## Method\nm\n\n## Results\ntier cold warm undo full screen AVFoundation FFmpeg licence\n'
      for block in "$@"; do printf '```json\n%s\n```\n' "$block"; done
      printf '\n## Verdict\n%s, because.\n\n## Consequences for the design\nc\n' "$verdict"; } > "$file"
}

expect() {  # expect pass|fail NAME COMMAND...
    want=$1; name=$2; shift 2
    if "$@" >"$tmp/out" 2>&1; then got=pass; else got=fail; fi
    if [ "$got" != "$want" ]; then
        echo "control FAILED: $name should $want" >&2
        cat "$tmp/out" >&2
        exit 1
    fi
    echo "ok: $name: $got as expected ($(tail -1 "$tmp/out" | cut -c1-110))"
}

# S1 reader
reader="$py $here/fakes/fake_reader.py"
deck=$(FAKE_MODE=good $py "$here/fakes/fake_reader.py" summary --lang deck x)
manim=$(FAKE_MODE=good $py "$here/fakes/fake_reader.py" summary --lang manim x)
doc "$tmp/s1.md" Holds "$deck" "$manim"
doc "$tmp/s1_one.md" Holds "$deck"
doc "$tmp/s1_verdict.md" Probably "$deck" "$manim"
sed '/^## Method/d' "$tmp/s1.md" > "$tmp/s1_heading.md"
export SPIKE_READER="$reader"
expect pass reader_good env FAKE_MODE=good SPIKE_FINDINGS="$tmp/s1.md" $py "$here/check_reader.py"
expect fail reader_wrong_tier env FAKE_MODE=flip SPIKE_FINDINGS="$tmp/s1.md" $py "$here/check_reader.py"
expect fail reader_wrong_construct env FAKE_MODE=construct SPIKE_FINDINGS="$tmp/s1.md" $py "$here/check_reader.py"
expect fail reader_locked_sum env FAKE_MODE=badsum SPIKE_FINDINGS="$tmp/s1.md" $py "$here/check_reader.py"
expect fail reader_unquoted_summary env FAKE_MODE=good SPIKE_FINDINGS="$tmp/s1_one.md" $py "$here/check_reader.py"
expect fail reader_bad_verdict env FAKE_MODE=good SPIKE_FINDINGS="$tmp/s1_verdict.md" $py "$here/check_reader.py"
expect fail reader_missing_heading env FAKE_MODE=good SPIKE_FINDINGS="$tmp/s1_heading.md" $py "$here/check_reader.py"
unset SPIKE_READER

# S3 worker (needs the spike's Python environment, made by the readiness setup)
doc "$tmp/s3.md" "Holds with changes"
export SPIKE_WORKER="$vpy $here/fakes/fake_worker.py" SPIKE_FINDINGS="$tmp/s3.md" SPIKE_WORKER_RUST="true"
expect pass worker_good env FAKE_MODE=good "$vpy" "$here/check_worker.py"
expect fail worker_offset env FAKE_MODE=offset "$vpy" "$here/check_worker.py"
expect fail worker_no_error_reply env FAKE_MODE=noerror "$vpy" "$here/check_worker.py"
expect fail worker_wrong_colour env FAKE_MODE=colour "$vpy" "$here/check_worker.py"
expect fail worker_slow_warm_frame env FAKE_MODE=slow "$vpy" "$here/check_worker.py"
expect fail worker_rust_client env FAKE_MODE=good SPIKE_WORKER_RUST="false" "$vpy" "$here/check_worker.py"
unset SPIKE_WORKER SPIKE_WORKER_RUST

# S4 decode
doc "$tmp/s4.md" Holds
export SPIKE_DECODE_BENCH="$py $here/fakes/fake_decode.py bench" SPIKE_DECODE_PLAY="$py $here/fakes/fake_decode.py play" \
       SPIKE_FINDINGS="$tmp/s4.md"
expect pass decode_good env FAKE_MODE=good $py "$here/check_decode.py"
expect fail decode_channel_order env FAKE_MODE=rgba $py "$here/check_decode.py"
expect fail decode_frame_count env FAKE_MODE=short $py "$here/check_decode.py"
expect fail decode_player_pacing env FAKE_MODE=oneframe $py "$here/check_decode.py"
expect fail decode_all_dropped env FAKE_MODE=alldropped $py "$here/check_decode.py"
expect fail decode_corrupt_region env FAKE_MODE=patch $py "$here/check_decode.py"
unset SPIKE_DECODE_BENCH SPIKE_DECODE_PLAY

# S2 editor
doc "$tmp/s2.md" Fails
printf '[dependencies]\ngpui-component = { workspace = true }\n' > "$tmp/editor.toml"
printf '[dependencies]\ngpui = { workspace = true }\n' > "$tmp/editor_plain.toml"
export SPIKE_EDITOR_TEST="$py $here/fakes/fake_editor.py test" SPIKE_EDITOR_BIN="$py $here/fakes/fake_editor.py run" \
       SPIKE_FINDINGS="$tmp/s2.md"
expect pass editor_good env FAKE_MODE=good SPIKE_EDITOR_MANIFEST="$tmp/editor.toml" $py "$here/check_editor.py"
expect fail editor_missing_test env FAKE_MODE=missing SPIKE_EDITOR_MANIFEST="$tmp/editor.toml" $py "$here/check_editor.py"
expect fail editor_no_display env FAKE_MODE=nodisplay SPIKE_EDITOR_MANIFEST="$tmp/editor.toml" $py "$here/check_editor.py"
expect fail editor_not_full_screen env FAKE_MODE=windowed SPIKE_EDITOR_MANIFEST="$tmp/editor.toml" $py "$here/check_editor.py"
expect fail editor_wrong_size env FAKE_MODE=wrongsize SPIKE_EDITOR_MANIFEST="$tmp/editor.toml" $py "$here/check_editor.py"
expect fail editor_not_gpui_component env FAKE_MODE=good SPIKE_EDITOR_MANIFEST="$tmp/editor_plain.toml" $py "$here/check_editor.py"

# Linear map
expect pass linear_good $py "$here/check_linear.py"
sed 's/= "SCE-/= "XYZ-/' "$here/linear_issues.toml" > "$tmp/issues.toml"
expect fail linear_bad_id env LINEAR_ISSUES="$tmp/issues.toml" $py "$here/check_linear.py"
echo "negative controls ok"
