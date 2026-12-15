#!/bin/sh
# Acceptance: the app binary starts in a non-GUI mode and reports its version.
set -eu
out=$(cargo run --quiet -p scenima -- --version)
echo "$out"
echo "$out" | grep -Eq '^scenima [0-9]+\.[0-9]+\.[0-9]+' || { echo "unexpected --version output" >&2; exit 1; }
