# export: check_export.py against fakes/fake_export.py, which embeds the fake render tool's final clips (sourced by
# negative_controls.sh).
src="$tmp/ws-deck-src"
mkdir -p "$src/slides"
printf 'from scenima import *\n\n\nclass Optima(Slide):\n    pass\n' >"$src/slides/optima.py"
printf 'from scenima import *\n\n\nclass ZeroInput(Slide):\n    pass\n' >"$src/slides/zero_input.py"
export WS_DECK_SOURCE="$src" WS_WORK="$tmp/ws-work" \
       WS_RUNTIME="$py $here/fakes/fake_runtime.py" WS_RENDER="$py $here/fakes/fake_render.py" \
       WS_EXPORT="$py $here/fakes/fake_export.py"
expect pass "export good" env FAKE_MODE=good $py "$here/check_export.py"
for flaw in external missingvideo table untrusted preloadnone; do
    expect fail "export $flaw" env FAKE_MODE=$flaw $py "$here/check_export.py"
done
unset WS_DECK_SOURCE WS_WORK WS_RUNTIME WS_RENDER WS_EXPORT
