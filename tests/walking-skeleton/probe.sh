#!/bin/sh
# Readiness probe for walking-skeleton: tools every check needs. Changes nothing.
set -eu
root=$(pwd)
sh "$root/tests/foundation/py.sh" -c 'import sys; print("python", sys.version.split()[0])'
git --version
cargo --version
cargo clippy --version
uv --version
ffmpeg -hide_banner -encoders 2>/dev/null | grep -q libx264 || { echo "ffmpeg with libx264 is required" >&2; exit 1; }
ffprobe -version | head -1
latex --version | head -1
dvisvgm --version
if [ "$(uname -s)" = Darwin ]; then
    xcrun metal --version >/dev/null 2>&1 || { echo "the Xcode Metal toolchain is required" >&2; exit 1; }
    pkg-config --atleast-version=62 libavcodec || { echo "FFmpeg development libraries (libavcodec >= 62) are required for the ffmpeg backend" >&2; exit 1; }
fi
sh "$root/tests/walking-skeleton/py.sh" -c 'import numpy, PIL; print("check env: numpy", numpy.__version__, "pillow", PIL.__version__)'
