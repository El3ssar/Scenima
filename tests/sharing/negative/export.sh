# export: check_export.py and check_cold.py (noshell never asks the login shell) against fakes/fake_export.py, which
# embeds the fake render tool's final clips (sourced by negative_controls.sh).
src="$tmp/deck-src"
mkdir -p "$src/slides"
printf 'from scenima import *\n\n\nclass Optima(Slide):\n    pass\n' >"$src/slides/optima.py"
printf 'from scenima import *\n\n\nclass ZeroInput(Slide):\n    pass\n' >"$src/slides/zero_input.py"
export SH_DECK_SOURCE="$src" \
       SH_RUNTIME="$py $here/fakes/fake_runtime.py" SH_RENDER="$py $here/fakes/fake_render.py" \
       SH_EXPORT="$py $here/fakes/fake_export.py"
expect pass "export good" env FAKE_MODE=good $py "$here/check_export.py"
for flaw in external missingvideo table preloadnone; do
    expect fail "export $flaw" env FAKE_MODE=$flaw $py "$here/check_export.py"
done
expect pass "cold good" env FAKE_MODE=good $py "$here/check_cold.py"
expect fail "cold noshell" env FAKE_MODE=noshell $py "$here/check_cold.py"
unset SH_DECK_SOURCE SH_RUNTIME SH_RENDER SH_EXPORT
