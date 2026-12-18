#!/bin/sh
# Run one sharing check: sh tests/sharing/run.sh NAME (README "How the checks run"). Prepares what it needs itself,
# idempotently: the pinned check environment (uv sync --frozen against uv's cache) in the checks cache, outside the
# projection, which a check never writes.
set -eu
name=$1
here=$(cd "$(dirname "$0")" && pwd)
root=$(cd "$here/../.." && pwd)
cd "$root"
case "$(uname -s)" in
    Darwin) base="$HOME/Library/Caches" ;;
    *) base="${XDG_CACHE_HOME:-$HOME/.cache}" ;;
esac
SCENIMA_CHECKS=${SCENIMA_CHECKS:-$base/scenima-checks}
export SCENIMA_CHECKS PYTHONDONTWRITEBYTECODE=1
mkdir -p "$SCENIMA_CHECKS"
if [ "$name" = fmt ]; then
    exec cargo fmt --all --check
fi
UV_PROJECT_ENVIRONMENT="$SCENIMA_CHECKS/py" uv sync --frozen --quiet --project "$here/py" >&2
case "$name" in
    negative) SH_PY="$SCENIMA_CHECKS/py/bin/python" exec sh "$here/negative_controls.sh" ;;
esac
exec "$SCENIMA_CHECKS/py/bin/python" -I -B "$here/check_$name.py"
