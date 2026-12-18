# language: check_language.py against the fake runtime and render tool, whose worker methods are
# fakes/fake_worker_methods.py.
# The deck source is a stand-in (the fake worker draws the reference pictures whatever the slide code says).
src="$tmp/language-src"
mkdir -p "$src/slides"
printf 'from scenima import *\n\n\nclass Optima(Slide):\n    title = "Optimal hyperparameters"\n' >"$src/slides/optima.py"
printf 'from scenima import *\n\n\nclass ZeroInput(Slide):\n    title = "Zero input"\n' >"$src/slides/zero_input.py"
{
    echo "# Porting ZeroInput and Optima"
    echo
    echo "A stand-in for the negative controls. ZeroInput keeps its formula pieces, reshapes and the zero-input"
    echo "activity drawing; Optima keeps its three marginals pictures and dissolves between them. What changed:"
    echo "pictures are drawn in the frame instead of as Keynote objects, and the data is read through asset paths."
} >"$src/PORTING.md"
export SH_RUNTIME="$py $here/fakes/fake_runtime.py" SH_RENDER="$py $here/fakes/fake_render.py"
export SH_DECK_SOURCE="$src"
expect pass "language good" env FAKE_MODE=good $py "$here/check_language.py"
for flaw in shifted steps long nofaststart pixfmt notes mp4 draft; do
    expect fail "language $flaw" env FAKE_MODE=$flaw $py "$here/check_language.py"
done
unset SH_RUNTIME SH_RENDER SH_DECK_SOURCE
