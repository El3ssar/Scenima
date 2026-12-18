# render: check_render.py against fakes/fake_render.py (a real content-hash cache over fake frames and clips).
# The mini deck is a stand-in with the parts the check edits: two slide files (the fake knows class Hello: two
# steps), a lib module, a CSV asset, the theme.
src="$tmp/render-src"
mkdir -p "$src/slides" "$src/lib" "$src/assets/data"
printf 'from scenima import *\n\n\nclass Hello(Slide):\n    title = "First"\n' >"$src/slides/first.py"
printf 'from scenima import *\n\n\nclass Hello(Slide):\n    title = "Second"\n' >"$src/slides/second.py"
printf 'def label(words):\n    return words\n' >"$src/lib/labels.py"
printf 'n\n1\n2\n' >"$src/assets/data/rows.csv"
printf '[colors]\nBG = "#FFFFFF"\nGREEN = "#2E9E5B"\n\n[fonts]\nBODY = "Avenir Next"\n' >"$src/theme.toml"
export SH_RUNTIME="$py $here/fakes/fake_runtime.py" SH_RENDER="$py $here/fakes/fake_render.py" SH_MINI_SOURCE="$src"
expect pass "render good" env FAKE_MODE=good $py "$here/check_render.py"
for flaw in nocache overinvalidate underinvalidate nopriority failcache; do
    expect fail "render $flaw" env FAKE_MODE=$flaw $py "$here/check_render.py"
done
unset SH_RUNTIME SH_RENDER SH_MINI_SOURCE
