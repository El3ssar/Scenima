# app: check_app.py against fakes/fake_app.py (automation and --list-displays), which renders through the fake render
# tool and keeps fake_scn_tool's trust store; check_fonts.py against fakes/fake_cargo_tree.py (nofonts drops
# font-kit); check_cached.py against the same fake app (coldopen starts a worker for a cached deck, noready never says
# deck_ready). Sourced by negative_controls.sh.
src="$tmp/ws-deck-src"
mkdir -p "$src/slides"
printf 'from scenima import *\n\n\nclass Optima(Slide):\n    pass\n' >"$src/slides/optima.py"
printf 'from scenima import *\n\n\nclass ZeroInput(Slide):\n    pass\n' >"$src/slides/zero_input.py"
export WS_DECK_SOURCE="$src" WS_WORK="$tmp/ws-work" \
       WS_RUNTIME="$py $here/fakes/fake_runtime.py" WS_RENDER="$py $here/fakes/fake_render.py" \
       WS_APP="$py $here/fakes/fake_app.py" WS_CARGO_TREE="$py $here/fakes/fake_cargo_tree.py"
expect pass "app good" env FAKE_MODE=good $py "$here/check_app.py"
expect pass "fonts good" env FAKE_MODE=good $py "$here/check_fonts.py"
expect fail "fonts nofonts" env FAKE_MODE=nofonts $py "$here/check_fonts.py"
expect pass "cached good" env FAKE_MODE=good $py "$here/check_cached.py"
for flaw in coldopen noready; do
    expect fail "cached $flaw" env FAKE_MODE=$flaw $py "$here/check_cached.py"
done
for flaw in trustall windowed backplays noframe idonly installs; do
    expect fail "app $flaw" env FAKE_MODE=$flaw $py "$here/check_app.py"
done
unset WS_DECK_SOURCE WS_WORK WS_RUNTIME WS_RENDER WS_APP WS_CARGO_TREE
