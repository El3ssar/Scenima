# player: check_player.py against fakes/fake_player.py, which takes steps from the fake runtime and clips from the
# fake render tool (sourced by negative_controls.sh). SH_WORK keeps the fakes' home and caches out of target/.
src="$tmp/deck-src"
mkdir -p "$src/slides"
printf 'from scenima import *\n\n\nclass Optima(Slide):\n    pass\n' >"$src/slides/optima.py"
printf 'from scenima import *\n\n\nclass ZeroInput(Slide):\n    pass\n' >"$src/slides/zero_input.py"
export SH_DECK_SOURCE="$src" \
       SH_RUNTIME="$py $here/fakes/fake_runtime.py" SH_RENDER="$py $here/fakes/fake_render.py" \
       SH_PLAYER="$py $here/fakes/fake_player.py" SH_PLAYER_FFMPEG="$py $here/fakes/fake_player.py"
expect pass "player good" env FAKE_MODE=good $py "$here/check_player.py"
for flaw in backplays noautoplay pressplaying wrongframe; do
    expect fail "player $flaw" env FAKE_MODE=$flaw $py "$here/check_player.py"
done
unset SH_DECK_SOURCE SH_RUNTIME SH_RENDER SH_PLAYER SH_PLAYER_FFMPEG
