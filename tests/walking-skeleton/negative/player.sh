# player: check_player.py against fakes/fake_player.py, which takes steps from the fake runtime and clips from the
# fake render tool (sourced by negative_controls.sh). WS_WORK keeps the fakes' home and caches out of target/.
src="$tmp/ws-deck-src"
mkdir -p "$src/slides"
printf 'from scenima import *\n\n\nclass Optima(Slide):\n    pass\n' >"$src/slides/optima.py"
printf 'from scenima import *\n\n\nclass ZeroInput(Slide):\n    pass\n' >"$src/slides/zero_input.py"
export WS_DECK_SOURCE="$src" WS_WORK="$tmp/ws-work" \
       WS_RUNTIME="$py $here/fakes/fake_runtime.py" WS_RENDER="$py $here/fakes/fake_render.py" \
       WS_PLAYER="$py $here/fakes/fake_player.py" WS_PLAYER_FFMPEG="$py $here/fakes/fake_player.py"
expect pass "player good" env FAKE_MODE=good $py "$here/check_player.py"
for flaw in backplays noautoplay pressplaying wrongframe; do
    expect fail "player $flaw" env FAKE_MODE=$flaw $py "$here/check_player.py"
done
unset WS_DECK_SOURCE WS_WORK WS_RUNTIME WS_RENDER WS_PLAYER WS_PLAYER_FFMPEG
