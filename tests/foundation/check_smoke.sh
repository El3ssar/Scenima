#!/bin/sh
# Acceptance (F1): the app binary reports its version without opening a window.
set -eu
out=$(cargo run --quiet -p scenima -- --version)
echo "$out"
printf '%s\n' "$out" | grep -Eqx 'scenima [0-9]+\.[0-9]+\.[0-9]+(-[0-9A-Za-z.-]+)?' || {
    echo "unexpected --version output" >&2
    exit 1
}
