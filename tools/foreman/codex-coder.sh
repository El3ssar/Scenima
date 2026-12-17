#!/bin/sh
# Foreman coder provider: Codex in its workspace-write sandbox with network access,
# so the coder can fetch crates and Python packages. Use: milestone run --coder "$PWD/tools/foreman/codex-coder.sh"
# Reads the prompt on stdin; prints only the final {"verdict","message"} JSON on stdout.
set -eu
dir=$(mktemp -d)
trap 'rm -rf "$dir"' EXIT
cat > "$dir/schema.json" <<'JSON'
{"type":"object","properties":{"verdict":{"type":"string","enum":["done","blocked"]},"message":{"type":"string"}},"required":["verdict","message"],"additionalProperties":false}
JSON
codex exec --ephemeral --ignore-user-config --sandbox workspace-write \
  -c sandbox_workspace_write.network_access=true \
  --output-schema "$dir/schema.json" --output-last-message "$dir/answer" - >&2
cat "$dir/answer"
