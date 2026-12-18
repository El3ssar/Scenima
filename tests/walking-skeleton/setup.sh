#!/bin/sh
# Readiness setup for walking-skeleton (runs with network): the check environment, the uv cache for the pinned
# runtime (so the runtime installs in the checks need no network), and the crate cache.
set -eu
root=$(pwd)
uv sync --frozen --project "$root/tests/walking-skeleton/py"
warm="$root/target/walking-skeleton/warm-runtime"
mkdir -p "$warm"
cp "$root/python/runtime/pyproject.toml" "$root/python/runtime/uv.lock" "$root/python/runtime/.python-version" "$warm/"
UV_PROJECT_ENVIRONMENT="$warm/venv" uv sync --frozen --project "$warm"
cargo fetch
