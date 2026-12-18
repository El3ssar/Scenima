# W2 runtime (sourced by negative_controls.sh)
export WS_RUNTIME="$py $here/fakes/fake_runtime.py"
expect pass runtime_good env FAKE_MODE=good $py "$here/check_runtime.py"
for flaw in reinstall onepid nodeadline nocrash wrongmanim layout noprotocol nodrop; do
    expect fail "runtime_$flaw" env FAKE_MODE=$flaw $py "$here/check_runtime.py"
done
unset WS_RUNTIME
