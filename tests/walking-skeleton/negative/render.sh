# render: check_render.py against fakes/fake_render.py (a real content-hash cache over fake frames and clips).
# The deck source is a stand-in with the parts the check edits: slide files, a lib module, a CSV asset, the theme.
src="$tmp/render-src"
mkdir -p "$src/slides" "$src/lib" "$src/assets/data/campaign"
printf 'from scenima import *\n\n\nclass Optima(Slide):\n    title = "Optimal hyperparameters"\n' >"$src/slides/optima.py"
printf 'from scenima import *\n\n\nclass ZeroInput(Slide):\n    title = "Zero input"\n' >"$src/slides/zero_input.py"
printf 'def centre_line(*a):\n    pass\n' >"$src/lib/layout.py"
printf 'trial,efh_lambda\n0,3.65\n' >"$src/assets/data/campaign/henon.csv"
printf '[colors]\nBG = "#FFFFFF"\nGREEN = "#2E9E5B"\n\n[fonts]\nBODY = "Avenir Next"\n' >"$src/theme.toml"
export WS_RUNTIME="$py $here/fakes/fake_runtime.py"
export WS_RENDER="$py $here/fakes/fake_render.py"
export WS_DECK_SOURCE="$src"
expect pass "render good" env FAKE_MODE=good $py "$here/check_render.py"
for flaw in nocache overinvalidate underinvalidate nopriority failcache; do
    expect fail "render $flaw" env FAKE_MODE=$flaw $py "$here/check_render.py"
done
unset WS_RUNTIME WS_RENDER WS_DECK_SOURCE
