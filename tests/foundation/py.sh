#!/bin/sh
# Run a check script with the first Python >= 3.11 found (tomllib needed), isolated.
set -eu
for py in python3.14 python3.13 python3.12 python3.11 python3; do
    if command -v "$py" >/dev/null 2>&1 && "$py" -c 'import tomllib' 2>/dev/null; then
        exec "$py" -I "$@"
    fi
done
echo "Python 3.11 or newer is required" >&2
exit 2
