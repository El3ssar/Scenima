#!/bin/sh
# Negative controls: fmt, clippy and test gates must fail on bad input.
# Works on a throwaway copy; never touches the checkout.
set -eu
root=$(pwd)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
export CARGO_TARGET_DIR="$root/target/negative-controls"
lib=crates/scn-core/src/lib.rs
[ -f "$lib" ] || { echo "missing $lib" >&2; exit 1; }

fresh() {
    rm -rf "$tmp/repo"
    mkdir "$tmp/repo"
    git -C "$root" ls-files -z | (cd "$root" && xargs -0 tar cf -) | (cd "$tmp/repo" && tar xf -)
    cp -R "$root/crates" "$tmp/repo/" 2>/dev/null || true
    for f in Cargo.toml Cargo.lock rust-toolchain.toml; do
        [ -f "$root/$f" ] && cp "$root/$f" "$tmp/repo/$f"
    done
}

expect_fail() {
    name=$1; shift
    if (cd "$tmp/repo" && "$@") >/dev/null 2>&1; then
        echo "negative control FAILED: $name passed on bad input" >&2
        exit 1
    fi
    echo "ok: $name rejects bad input"
}

fresh
printf '\npub fn   badly_formatted( ) {}\n' >> "$tmp/repo/$lib"
expect_fail fmt cargo fmt --all --check

fresh
printf '\npub fn clippy_bait() -> bool { let v = vec![1]; v.len() == 0 }\n' >> "$tmp/repo/$lib"
expect_fail clippy cargo clippy -p scn-core --all-targets -- -D warnings

fresh
printf '\n#[cfg(test)]\nmod negative_control {\n    #[test]\n    fn fails() {\n        assert_eq!(1, 2);\n    }\n}\n' >> "$tmp/repo/$lib"
expect_fail test cargo test -p scn-core

fresh
printf '      - run: echo no checks\n' > "$tmp/repo/.github/workflows/ci.yml" 2>/dev/null || { mkdir -p "$tmp/repo/.github/workflows"; printf 'on: push\n' > "$tmp/repo/.github/workflows/ci.yml"; }
expect_fail ci_config python3 -I "$root/tests/foundation/check_ci.py"
echo "negative controls ok"
