# tree: fake repository trees (sourced by negative_controls.sh)
tree_good() {  # tree_good DIR: a tree with the five crates, the spikes gone and no trust store
    rm -rf "$1"
    mkdir -p "$1/docs/spikes" "$1/crates/scn-core/src"
    for doc in s1-reader s2-editor s3-worker s4-decode; do echo "# $doc" > "$1/docs/spikes/$doc.md"; done
    printf '[workspace]\nmembers = ["crates/scn-core", "crates/scn-runtime", "crates/scn-media", "crates/scn-export", "crates/scenima"]\nresolver = "3"\n' \
        > "$1/Cargo.toml"
    for crate in scn-core scn-runtime scn-media scn-export scenima; do
        mkdir -p "$1/crates/$crate"
        printf '[package]\nname = "%s"\nversion.workspace = true\n' "$crate" > "$1/crates/$crate/Cargo.toml"
    done
    printf 'mod known;\npub use known::remember;\n' > "$1/crates/scn-core/src/lib.rs"
    mkdir -p "$1/target/debug/build/x"
    printf '[package]\nname = "x"\n# spikes/worker\n' > "$1/target/debug/build/x/Cargo.toml"
}
c="$tmp/tree"
tree_good "$c/good"
tree_good "$c/spikes_left"; mkdir -p "$c/spikes_left/spikes/worker/src"
tree_good "$c/risk_left"; mkdir -p "$c/risk_left/tests/risk-spikes"
tree_good "$c/extra_member"
printf '[workspace]\nmembers = ["crates/scn-core", "crates/scn-runtime", "crates/scn-media", "crates/scn-export", "crates/scenima", "spikes/editor"]\n' \
    > "$c/extra_member/Cargo.toml"
tree_good "$c/docs_deleted"; rm "$c/docs_deleted/docs/spikes/s3-worker.md"
tree_good "$c/toml_mentions"
printf '[package]\nname = "scenima"\n[dependencies]\nspike-editor = { path = "../../spikes/editor" }\n' \
    > "$c/toml_mentions/crates/scenima/Cargo.toml"
tree_good "$c/trust_module"; printf '// kept\n' > "$c/trust_module/crates/scn-core/src/trust.rs"
tree_good "$c/trust_gate"; mkdir -p "$c/trust_gate/crates/scn-export/src"
printf 'if !trust::is_trusted_in(home, &deck)? { return Err(Error::Untrusted); }\n' > "$c/trust_gate/crates/scn-export/src/lib.rs"
tree_good "$c/trust_json"; mkdir -p "$c/trust_json/crates/scenima/src"
printf 'let store = home.join("trust.json");\n' > "$c/trust_json/crates/scenima/src/app.rs"
expect pass tree_good env SH_TREE_ROOT="$c/good" $py "$here/check_tree.py"
for flaw in spikes_left risk_left extra_member docs_deleted toml_mentions trust_module trust_gate trust_json; do
    expect fail "tree_$flaw" env SH_TREE_ROOT="$c/$flaw" $py "$here/check_tree.py"
done
unset c
