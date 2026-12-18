# cleanup: fake repository trees (sourced by negative_controls.sh)
cleanup_tree() {  # cleanup_tree DIR: a tree after a correct cleanup
    rm -rf "$1"
    mkdir -p "$1/docs/spikes"
    for doc in s1-reader s2-editor s3-worker s4-decode; do echo "# $doc" > "$1/docs/spikes/$doc.md"; done
    printf '[workspace]\nmembers = ["crates/scn-core", "crates/scn-runtime", "crates/scn-media", "crates/scn-export", "crates/scenima"]\nresolver = "3"\n' \
        > "$1/Cargo.toml"
    for crate in scn-core scn-runtime scn-media scn-export scenima; do
        mkdir -p "$1/crates/$crate"
        printf '[package]\nname = "%s"\nversion.workspace = true\n' "$crate" > "$1/crates/$crate/Cargo.toml"
    done
    mkdir -p "$1/target/debug/build/x"
    printf '[package]\nname = "x"\n# spikes/worker\n' > "$1/target/debug/build/x/Cargo.toml"
}
c="$tmp/cleanup"
cleanup_tree "$c/good"
cleanup_tree "$c/spikes_left"; mkdir -p "$c/spikes_left/spikes/worker/src"
cleanup_tree "$c/risk_left"; mkdir -p "$c/risk_left/tests/risk-spikes"
cleanup_tree "$c/extra_member"
printf '[workspace]\nmembers = ["crates/scn-core", "crates/scn-runtime", "crates/scn-media", "crates/scn-export", "crates/scenima", "spikes/editor"]\n' \
    > "$c/extra_member/Cargo.toml"
cleanup_tree "$c/docs_deleted"; rm "$c/docs_deleted/docs/spikes/s3-worker.md"
cleanup_tree "$c/toml_mentions"
printf '[package]\nname = "scenima"\n[dependencies]\nspike-editor = { path = "../../spikes/editor" }\n' \
    > "$c/toml_mentions/crates/scenima/Cargo.toml"
expect pass cleanup_good env WS_CLEANUP_ROOT="$c/good" $py "$here/check_cleanup.py"
expect fail cleanup_spikes_left env WS_CLEANUP_ROOT="$c/spikes_left" $py "$here/check_cleanup.py"
expect fail cleanup_risk_spikes_left env WS_CLEANUP_ROOT="$c/risk_left" $py "$here/check_cleanup.py"
expect fail cleanup_extra_member env WS_CLEANUP_ROOT="$c/extra_member" $py "$here/check_cleanup.py"
expect fail cleanup_docs_deleted env WS_CLEANUP_ROOT="$c/docs_deleted" $py "$here/check_cleanup.py"
expect fail cleanup_toml_mentions_spikes env WS_CLEANUP_ROOT="$c/toml_mentions" $py "$here/check_cleanup.py"
unset c
