#!/bin/sh
# Readiness probe for risk-spikes: tools every check needs. Changes nothing.
set -eu
root=$(pwd)
sh "$root/tests/foundation/py.sh" -c 'import sys; print("python", sys.version.split()[0])'
git --version
cargo --version
cargo clippy --version
uv --version
ffmpeg -hide_banner -encoders 2>/dev/null | grep -q libx264 || { echo "ffmpeg with libx264 is required" >&2; exit 1; }
pkg-config --atleast-version=62 libavcodec || { echo "FFmpeg development libraries (libavcodec >= 62) are required" >&2; exit 1; }
latex --version | head -1
dvisvgm --version
if [ "$(uname -s)" = Darwin ]; then
    xcrun metal --version >/dev/null 2>&1 || { echo "the Xcode Metal toolchain is required" >&2; exit 1; }
fi
"$root/spikes/worker/python/.venv/bin/python" -c 'import manim; assert manim.__version__ == "0.22.1"; print("manim", manim.__version__)'
