#!/bin/sh
# Readiness setup for risk-spikes (runs with network): the spike's pinned Python environment and the crate cache.
set -eu
uv sync --frozen --project spikes/worker/python
cargo fetch
