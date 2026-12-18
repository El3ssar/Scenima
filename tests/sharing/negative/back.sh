# back: check_back.py against the fakes: render (back_to_opening from the fake frames), player, export and app. Flaws:
# renderwrongopening (the render tool inverts the facts), playeroldback and appoldback (Back ignores them),
# tablenoopening (the step table lacks them). Sourced by negative_controls.sh.
src="$tmp/deck-src"
mkdir -p "$src/slides"
printf 'from scenima import *\n\n\nclass Optima(Slide):\n    pass\n' >"$src/slides/optima.py"
printf 'from scenima import *\n\n\nclass ZeroInput(Slide):\n    pass\n' >"$src/slides/zero_input.py"
export SH_DECK_SOURCE="$src" \
       SH_RUNTIME="$py $here/fakes/fake_runtime.py" SH_RENDER="$py $here/fakes/fake_render.py" \
       SH_PLAYER="$py $here/fakes/fake_player.py" SH_PLAYER_FFMPEG="$py $here/fakes/fake_player.py" \
       SH_EXPORT="$py $here/fakes/fake_export.py" SH_APP="$py $here/fakes/fake_app.py"
expect pass "back good" env FAKE_MODE=good $py "$here/check_back.py"
for flaw in renderwrongopening playeroldback tablenoopening appoldback; do
    expect fail "back $flaw" env FAKE_MODE=$flaw $py "$here/check_back.py"
done
unset SH_DECK_SOURCE SH_RUNTIME SH_RENDER SH_PLAYER SH_PLAYER_FFMPEG SH_EXPORT SH_APP
