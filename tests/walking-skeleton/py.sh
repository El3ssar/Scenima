#!/bin/sh
# Run a walking-skeleton check in its pinned environment (tests/walking-skeleton/py: Pillow, NumPy), isolated.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
py="$here/py/.venv/bin/python"
if [ ! -x "$py" ]; then
    echo "the check environment is missing: run sh tests/walking-skeleton/setup.sh" >&2
    exit 2
fi
exec "$py" -I "$@"
