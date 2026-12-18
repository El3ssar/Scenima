#!/bin/sh
# Negative controls: each walking-skeleton check must reject bad output and accept good output. The tools under
# test are replaced by fakes (fakes/), so this runs before any task exists and needs no runtime install.
# One block per check in negative/*.sh, sourced in order; each uses expect() below.
set -eu
root=$(pwd)
here="$root/tests/walking-skeleton"
py="sh $here/py.sh"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
export WS_SCN_TOOL="$py $here/fakes/fake_scn_tool.py"
export WS_KILL_AFTER=0.5 WS_WORK="$tmp/ws-work"   # keep fake runtimes and caches out of target/

expect() {  # expect pass|fail NAME COMMAND...
    want=$1; name=$2; shift 2
    if "$@" >"$tmp/out" 2>&1; then got=pass; else got=fail; fi
    if [ "$got" != "$want" ]; then
        echo "control FAILED: $name should $want" >&2
        cat "$tmp/out" >&2
        exit 1
    fi
    echo "ok: $name: $got as expected ($(tail -1 "$tmp/out" | cut -c1-110))"
}

for block in ${WS_BLOCKS:-format runtime language render player app export back cleanup linear}; do
    . "$here/negative/$block.sh"
done
echo "all negative controls behave"
