#!/bin/sh
# Negative controls: every gate must reject bad input.
# Cargo gates mutate a throwaway copy of the workspace. The CI, docs and workspace-shape
# checkers are also tested against their own fixtures, so the controls mean something
# even before the ci and docs tasks have produced files.
set -eu
root=$(pwd)
here="$root/tests/foundation"
py="sh $here/py.sh"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
export CARGO_TARGET_DIR="$root/target/negative-controls"
work="$tmp/repo"

fresh() {
    rm -rf "$work"
    mkdir -p "$work"
    for p in Cargo.toml Cargo.lock rust-toolchain.toml crates .github tests \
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

expect_pass() {
    name=$1
    shift
    if ! (cd "$work" && "$@") >/dev/null 2>&1; then
        echo "positive control FAILED: $name rejected good input" >&2
        exit 1
    fi
    echo "ok: $name accepts good input"
}

lib=crates/scn-core/src/lib.rs

# Cargo gates: the unmodified copy must pass first (positive control)
fresh
[ -f "$work/$lib" ] || { echo "missing $lib" >&2; exit 1; }
expect_pass fmt_clean cargo fmt --all --check
expect_pass clippy_clean cargo clippy -p scn-core --all-targets -- -D warnings
expect_pass test_clean cargo test -p scn-core
printf '\npub fn   badly_formatted( ) {}\n' >> "$work/$lib"
expect_fail fmt cargo fmt --all --check

fresh
printf '\npub fn clippy_bait() -> bool {\n    let v = vec![1];\n    v.len() == 0\n}\n' >> "$work/$lib"
expect_fail clippy cargo clippy -p scn-core --all-targets -- -D warnings

fresh
printf '\n#[cfg(test)]\nmod negative_control {\n    #[test]\n    fn fails() {\n        assert_eq!(1, 2);\n    }\n}\n' >> "$work/$lib"
expect_fail test cargo test -p scn-core

# Smoke: a fake cargo printing a malformed version
fresh
mkdir -p "$work/shim"
printf '#!/bin/sh\necho "scenima 1.2.3garbage"\n' > "$work/shim/cargo"
chmod +x "$work/shim/cargo"
expect_fail smoke env PATH="$work/shim:$PATH" sh tests/foundation/check_smoke.sh

# CI checker against the good fixture and mutations of it
fresh
good="$here/fixtures/ci_good.yml"
bad="$work/ci.yml"
expect_pass ci_good $py "$here/check_ci.py" "$good"
mutate() {
    # mutate NAME OLD NEW: literal replacement (portable; no sed dialects)
    name=$1
    $py -c 'import sys; s=open(sys.argv[1]).read(); assert sys.argv[2] in s, sys.argv[2]; open(sys.argv[4],"w").write(s.replace(sys.argv[2], sys.argv[3]))' \
        "$good" "$2" "$3" "$bad"
    expect_fail "ci_$name" $py "$here/check_ci.py" "$bad"
}
nl='
'
mutate swallowed_test    'run: cargo test --workspace' 'run: cargo test --workspace || true'
mutate conditional_test  '        run: cargo test --workspace' "        if: runner.os == 'Linux'${nl}        run: cargo test --workspace"
mutate commented_fmt     'run: cargo fmt --all --check' 'run: echo skip # cargo fmt --all --check'
mutate write_perms       '  contents: read' '  contents: write'
mutate extra_branch      'branches: [main]' 'branches: [main, dev]'
mutate one_os            'os: [macos-latest, ubuntu-latest]' 'os: [ubuntu-latest]'
mutate other_macos       'macos-latest' 'macos-13'
mutate continue_on_error '      fail-fast: false' "      fail-fast: false${nl}    continue-on-error: true"
mutate apt_unconditional "        if: runner.os == 'Linux'${nl}" ''
mutate apt_packages      'libxkbcommon-dev libxkbcommon-x11-dev libwayland-dev libfontconfig-dev' 'curl'
mutate no_cache          'Swatinem/rust-cache@v2' 'actions/checkout@v4'
mutate no_metal          'run: xcrun -f metal >/dev/null 2>&1 || xcodebuild -downloadComponent MetalToolchain' 'run: echo skip'
mutate job_if            '    runs-on: ${{ matrix.os }}' "    if: false${nl}    runs-on: \${{ matrix.os }}"
mutate matrix_include    '        os: [macos-latest, ubuntu-latest]' "        os: [macos-latest, ubuntu-latest]${nl}        exclude:${nl}          - os: macos-latest"
mutate paths_filter      '  pull_request:' "  pull_request:${nl}    paths: [docs/**]"
mutate push_paths_ignore        '    branches: [main]' "    branches: [main]${nl}    paths-ignore: ['**']"
mutate shell_override    '      - name: Test' "      - name: Test${nl}        shell: bash"
mutate workdir_override  '      - name: Clippy' "      - name: Clippy${nl}        working-directory: nowhere"
mutate defaults_override 'jobs:' "defaults:${nl}  run:${nl}    shell: bash${nl}jobs:"
mutate pr_types          '  pull_request:' "  pull_request:${nl}    types: [closed]"
mutate quoted_if         '        run: cargo test --workspace' "        \"if\": runner.os == 'Linux'${nl}        run: cargo test --workspace"
mutate quoted_job_if     '    runs-on: ${{ matrix.os }}' "    'if': false${nl}    runs-on: \${{ matrix.os }}"
mutate decoy_os          "      matrix:${nl}        os: [macos-latest, ubuntu-latest]" "      x-decoy:${nl}        matrix:${nl}          os: [macos-latest, ubuntu-latest]${nl}      matrix:${nl}        os: [ubuntu-latest]"
mutate decoy_os_block    "    strategy:${nl}      fail-fast: false${nl}      matrix:${nl}        os: [macos-latest, ubuntu-latest]" "    x-notes: |${nl}      strategy:${nl}        matrix:${nl}          os: [macos-latest, ubuntu-latest]${nl}    strategy:${nl}      fail-fast: false${nl}      matrix:${nl}        os: [ubuntu-latest]"
# Positive control: quoted key-like text inside a block scalar is not a key
$py -c 'import sys; s=open(sys.argv[1]).read(); old="      - name: Test\n"; assert old in s; open(sys.argv[2],"w").write(s.replace(old, "      - name: |\n          \"if\": example text\n", 1))' "$good" "$bad"
expect_pass ci_block_scalar_text $py "$here/check_ci.py" "$bad"
# A top-level decoy os key with both platforms must not hide a one-platform matrix
$py -c 'import sys; s=open(sys.argv[1]).read(); s=s.replace("os: [macos-latest, ubuntu-latest]","os: [ubuntu-latest]"); s=s.replace("name: CI","name: CI\nx-meta:\n  os: [macos-latest, ubuntu-latest]",1); open(sys.argv[2],"w").write(s)' "$good" "$bad"
expect_fail ci_decoy_os_top $py "$here/check_ci.py" "$bad"
mutate extra_trigger     '  pull_request:' "  pull_request:${nl}  workflow_dispatch:"
printf '\n  other:\n    runs-on: ubuntu-latest\n    permissions: write-all\n    steps:\n      - run: echo hi\n' > "$tmp/job.txt"
cat "$good" "$tmp/job.txt" > "$bad"
expect_fail ci_job_permissions $py "$here/check_ci.py" "$bad"
printf '\n  second:\n    runs-on: ubuntu-latest\n    steps:\n      - run: cargo test --workspace\n' > "$tmp/job2.txt"
cat "$good" "$tmp/job2.txt" > "$bad"
expect_fail ci_second_job $py "$here/check_ci.py" "$bad"

# Docs checker: drop pre-alpha status from whatever README exists (or none)
fresh
if [ -f "$work/README.md" ]; then
    $py -c 'import re,sys; p=sys.argv[1]; s=open(p).read(); open(p,"w").write(re.sub(r"(?i)pre-alpha","stable",s))' "$work/README.md"
fi
expect_fail docs $py tests/foundation/check_docs.py
fresh
if [ -f "$work/CONTRIBUTING.md" ]; then
    $py -c 'import re,sys; p=sys.argv[1]; s=open(p).read(); open(p,"w").write(re.sub(r"(?i)\b(links?|linking|references?|referencing)\b","mentions",s))' "$work/CONTRIBUTING.md"
fi
expect_fail docs_pr_link $py tests/foundation/check_docs.py

# Workspace shape: loosen the gpui pin, add a third crate, add a root package
fresh
$py -c 'import re,sys; p=sys.argv[1]; s=open(p).read(); t=re.sub(r"(?m)^(\s*(gpui\s*=\s*\{?[^\n]*?|version\s*=\s*))\"=", r"\1" + chr(34) + "^", s); assert t != s, "no exact gpui pin found"; open(p,"w").write(t)' "$work/Cargo.toml"
expect_fail workspace_loose_gpui $py tests/foundation/check_workspace.py
fresh
mkdir -p "$work/crates/extra"
printf '[package]\nname = "extra"\nversion = "0.0.0"\nedition = "2024"\n' > "$work/crates/extra/Cargo.toml"
expect_fail workspace_third_crate $py tests/foundation/check_workspace.py
fresh
printf '\n[package]\nname = "root"\nversion = "0.0.0"\n' >> "$work/Cargo.toml"
expect_fail workspace_root_package $py tests/foundation/check_workspace.py

# Linear evidence: incomplete map must fail
fresh
printf 'workspace = "SCE-99"\n' > "$work/tests/foundation/linear_issues.toml"
mkdir -p "$work/.milestone" && cp "$root/.milestone/plan.toml" "$work/.milestone/plan.toml"
expect_fail linear $py tests/foundation/check_linear.py

echo "negative controls ok"
