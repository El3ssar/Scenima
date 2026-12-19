# stored: check_stored.py against fakes/fake_app.py, fake_export.py and fake_render.py (--store, --restore). Flaws:
# nosave (a save stores no renders), coldstored (an open ignores the stored renders and needs a runtime), exportcold
# (the export ignores them), storestale (renders of changed slides are kept and restored), slowstore (a save takes 3 s).
src="$tmp/deck-src"
mkdir -p "$src/slides"
printf 'from scenima import *\n\n\nclass Optima(Slide):\n    pass\n' >"$src/slides/optima.py"
printf 'from scenima import *\n\n\nclass ZeroInput(Slide):\n    pass\n' >"$src/slides/zero_input.py"
export SH_OPEN_BUDGET=30 SH_DECK_SOURCE="$src" SH_RUNTIME="$py $here/fakes/fake_runtime.py" SH_RENDER="$py $here/fakes/fake_render.py" \
       SH_APP="$py $here/fakes/fake_app.py" SH_EXPORT="$py $here/fakes/fake_export.py"
expect pass "stored good" env FAKE_MODE=good $py "$here/check_stored.py"
for flaw in nosave coldstored exportcold storestale slowstore; do
    expect fail "stored $flaw" env FAKE_MODE=$flaw $py "$here/check_stored.py"
done
unset SH_OPEN_BUDGET SH_DECK_SOURCE SH_RUNTIME SH_RENDER SH_APP SH_EXPORT
