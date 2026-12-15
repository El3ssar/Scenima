#!/bin/sh
# Negative controls: every gate must fail on bad input.
# Works on throwaway copies under a temp dir; never edits the checkout.
set -eu
root=$(pwd)
here="$root/tests/foundation"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
export CARGO_TARGET_DIR="$root/target/negative-controls"
work="$tmp/repo"

fresh() {
    rm -rf "$work"
    mkdir -p "$work"
    for p in Cargo.toml Cargo.lock rust-toolchain.toml crates .github .milestone tests \
             README.md CONTRIBUTING.md LICENSE-APACHE LICENSE-MIT; do
        if [ -e "$root/$p" ]; then
            cp -R "$root/$p" "$work/$p"
        fi
    done
}

expect_fail() {
    name=$1
    shift
    if (cd "$work" && "$@") >/dev/null 2>&1; then
        echo "negative control FAILED: $name accepted bad input" >&2
        exit 1
    fi
    echo "ok: $name rejects bad input"
}

lib=crates/scn-core/src/lib.rs

fresh
[ -f "$work/$lib" ] || { echo "missing $lib" >&2; exit 1; }
printf '\npub fn   badly_formatted( ) {}\n' >> "$work/$lib"
expect_fail fmt cargo fmt --all --check

fresh
printf '\npub fn clippy_bait() -> bool {\n    let v = vec![1];\n    v.len() == 0\n}\n' >> "$work/$lib"
expect_fail clippy cargo clippy -p scn-core --all-targets -- -D warnings

fresh
printf '\n#[cfg(test)]\nmod negative_control {\n    #[test]\n    fn fails() {\n        assert_eq!(1, 2);\n    }\n}\n' >> "$work/$lib"
expect_fail test cargo test -p scn-core

fresh
mkdir -p "$work/shim"
printf '#!/bin/sh\necho "scenima 1.2.3garbage"\n' > "$work/shim/cargo"
chmod +x "$work/shim/cargo"
expect_fail smoke env PATH="$work/shim:$PATH" sh tests/foundation/check_smoke.sh

fresh
mkdir -p "$work/.github/workflows"
printf 'on: push\njobs:\n  x:\n    runs-on: ubuntu-latest\n    steps:\n      # - run: cargo fmt --all --check\n      - run: echo hi\n' > "$work/.github/workflows/ci.yml"
expect_fail ci_config sh "$here/py.sh" tests/foundation/check_ci.py

fresh
if [ -f "$work/.github/workflows/ci.yml" ]; then
    printf '    continue-on-error: true\n' >> "$work/.github/workflows/ci.yml"
    expect_fail ci_continue_on_error sh "$here/py.sh" tests/foundation/check_ci.py
fi

fresh
if [ -f "$work/README.md" ]; then
    sed 's/[Pp]re-alpha/stable/g' "$work/README.md" > "$work/README.tmp" && mv "$work/README.tmp" "$work/README.md"
else
    printf 'nothing\n' > "$work/README.md"
fi
expect_fail docs sh "$here/py.sh" tests/foundation/check_docs.py

fresh
sed 's/^gpui *= *"=/gpui = "^/' "$work/Cargo.toml" > "$work/Cargo.tmp" && mv "$work/Cargo.tmp" "$work/Cargo.toml"
if grep -q 'gpui = "\^' "$work/Cargo.toml"; then
    expect_fail workspace_shape sh "$here/py.sh" tests/foundation/check_workspace.py
else
    printf '[package]\nname = "extra"\n' > "$work/crates/extra-Cargo.toml"
    mkdir -p "$work/crates/extra" && mv "$work/crates/extra-Cargo.toml" "$work/crates/extra/Cargo.toml"
    expect_fail workspace_shape sh "$here/py.sh" tests/foundation/check_workspace.py
fi

fresh
printf 'workspace = "SCE-99"\n' > "$work/tests/foundation/linear_issues.toml"
expect_fail linear sh "$here/py.sh" tests/foundation/check_linear.py

echo "negative controls ok"
