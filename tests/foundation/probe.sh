#!/bin/sh
# Readiness probe: tools every check needs. Runs nothing that changes the checkout.
set -eu
dir=$(dirname "$0")
sh "$dir/py.sh" -c 'import sys; print("python", sys.version.split()[0])'
git --version
cargo --version
cargo fmt --version
cargo clippy --version
if [ "$(uname -s)" = Darwin ]; then
    # gpui compiles Metal shaders at build time: full Xcode with the Metal toolchain is required.
    xcrun -f metal
fi
