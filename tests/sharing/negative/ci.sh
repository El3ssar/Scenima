# ci: check_ci.py against fixtures/ci/good.yml and broken copies of it (sourced by negative_controls.sh).
good="$here/fixtures/ci/good.yml"
expect pass "ci good" $py "$here/check_ci.py" "$good"
bad() {  # bad NAME SED_SCRIPT: a copy of good.yml changed by sed must fail
    sed "$2" "$good" >"$tmp/ci-$1.yml"
    expect fail "ci $1" $py "$here/check_ci.py" "$tmp/ci-$1.yml"
}
awk '/paths-ignore/ && !done { done = 1; next } { print }' "$good" >"$tmp/ci-pronly.yml"   # push filtered, PRs not
expect fail "ci pronly" $py "$here/check_ci.py" "$tmp/ci-pronly.yml"
bad nofilter '/paths-ignore/d'
bad ignoreall 's|paths-ignore: \["docs/\*\*"|paths-ignore: ["**", "docs/**"|'
bad ignorefixtures 's|"tests/walking-skeleton/\*.py"|"tests/walking-skeleton/**"|'
bad noconcurrency '/^concurrency:/,/cancel-in-progress/d'
bad nocancel 's/cancel-in-progress: true/cancel-in-progress: false/'
bad groupnoref 's/group: .*/group: ${{ github.workflow }}/'
bad notest '/cargo test --workspace/d'
bad clippysoft 's/-- -D warnings/-- -W warnings/'
bad nolinux 's/os: \[macos-latest, ubuntu-latest\]/os: [macos-latest]/'
bad nocache '/rust-cache/d'
bad swallow 's/run: cargo fmt --all --check/run: cargo fmt --all --check || true/'
