#!/bin/sh
# Negative controls: each sharing check must reject bad output and accept good output. The tools under test are
# replaced by fakes (fakes/), so this runs before any task exists, needs no runtime install and builds nothing.
# One block per check family in negative/*.sh; the blocks run in parallel, each in its own folder, and each uses
# expect() below. Run by run.sh (the check environment's python is $SH_PY).
set -eu
root=$(pwd)
here="$root/tests/sharing"
py="${SH_PY:-$SCENIMA_CHECKS/py/bin/python} -I -B"
top=$(mktemp -d)
trap 'rm -rf "$top"' EXIT

expect() {  # expect pass|fail NAME COMMAND...
    want=$1; name=$2; shift 2
    # A fresh home for every control, so a flawed run never reuses a good run's renders.
    if env SH_WORK="$tmp/work-$(echo "$name" | tr -c 'A-Za-z0-9_\n' '_')" "$@" >"$tmp/out" 2>&1; then got=pass; else got=fail; fi
    if [ "$got" != "$want" ]; then
        echo "control FAILED: $name should $want" >&2
        cat "$tmp/out" >&2
        exit 1
    fi
    echo "ok: $name: $got as expected ($(tail -1 "$tmp/out" | cut -c1-110))"
}

blocks=${SH_BLOCKS:-format runtime language render player app export back tree notice stored ci linear}
for block in $blocks; do
    (
        tmp="$top/$block"
        mkdir -p "$tmp"
        export SH_SCN_TOOL="$py $here/fakes/fake_scn_tool.py" SH_KILL_AFTER=0.5
        . "$here/negative/$block.sh"
    ) >"$top/$block.log" 2>&1 &
    echo $! >"$top/$block.pid"
done
failed=""
for block in $blocks; do
    if ! wait "$(cat "$top/$block.pid")"; then
        failed="$failed $block"
    fi
    cat "$top/$block.log"
done
if [ -n "$failed" ]; then
    echo "negative controls FAILED:$failed" >&2
    exit 1
fi
echo "all negative controls behave"
