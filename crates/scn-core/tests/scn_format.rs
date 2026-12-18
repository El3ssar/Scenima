use scn_core::{Deck, Error, trust};
use serde_json::json;
use std::fs::{self, File};
use std::io::Write;
use std::path::Path;
use tempfile::tempdir;
use zip::{ZipArchive, ZipWriter, write::FileOptions};

#[test]
fn round_trip_and_extract() {
    let dir = tempdir().unwrap();
    let source = dir.path().join("pair.py");
    let code = b"class A(Slide): pass\nclass B(Slide): pass\n";
    fs::write(&source, code).unwrap();
    let mut deck = Deck::create("Défense");
    let added = deck.import_slide(source).unwrap();
    assert_eq!(added[0].id, "pair");
    assert_eq!(added[1].id, "pair_2");
    deck.set_lib("helpers/util.py", b"x = 1").unwrap();
    let hash = deck.executable_hash();
    deck.add_asset("x", b"shared").unwrap();
    deck.add_asset("folder/y", b"shared").unwrap();
    deck.set_theme("[colors]\n".into()).unwrap();
    assert_eq!(hash, deck.executable_hash());

    let first = dir.path().join("first.scn");
    let second = dir.path().join("second.scn");
    deck.save(&first).unwrap();
    let loaded = Deck::open(&first).unwrap();
    assert_eq!(loaded.deck_id(), deck.deck_id());
    assert_eq!(loaded.executable_hash(), hash);
    assert_eq!(loaded.manifest().slides[1].class, "B");
    loaded.save(&second).unwrap();
    assert_eq!(fs::read(&first).unwrap(), fs::read(second).unwrap());
    let zip = ZipArchive::new(File::open(first).unwrap()).unwrap();
    assert_eq!(zip.len(), 6);

    let worker = dir.path().join("worker");
    loaded.extract(&worker).unwrap();
    for (name, data) in [
        ("slides/pair.py", code.as_slice()),
        ("lib/helpers/util.py", b"x = 1"),
        ("theme.toml", b"[colors]\n"),
        ("assets/x", b"shared"),
        ("assets/folder/y", b"shared"),
    ] {
        assert_eq!(fs::read(worker.join(name)).unwrap(), data);
    }
}

#[test]
fn trust_requires_the_same_id_and_code() {
    let home = tempdir().unwrap();
    let mut deck = Deck::create("A");
    assert!(!trust::is_trusted_in(&home, &deck).unwrap());
    trust::record_in(&home, &deck).unwrap();
    assert!(!trust::is_trusted_in(&home, &Deck::create("A")).unwrap());
    deck.add_asset("logo", b"data").unwrap();
    assert!(trust::is_trusted_in(&home, &deck).unwrap());
    deck.set_lib("main.py", b"x = 1").unwrap();
    assert!(!trust::is_trusted_in(&home, &deck).unwrap());
}

fn hand(path: &Path, manifest: Option<&[u8]>, extra: Option<&str>) -> scn_core::Result<Deck> {
    let mut zip = ZipWriter::new(File::create(path)?);
    let mut add = |name: &str, data: &[u8]| -> scn_core::Result<()> {
        zip.start_file(name, FileOptions::default())?;
        zip.write_all(data)?;
        Ok(())
    };
    if let Some(data) = manifest {
        add("manifest.json", data)?;
    }
    add("theme.toml", b"[colors]\n")?;
    add("editor.json", b"{}")?;
    add("slides/a.py", b"class A(Slide): pass")?;
    if let Some(name) = extra {
        add(name, b"x")?;
    }
    zip.finish()?;
    Deck::open(path)
}

#[test]
fn rejects_invalid_manifests_and_missing_references() {
    let dir = tempdir().unwrap();
    let path = dir.path().join("hand.scn");
    assert!(hand(&path, None, None).is_err());
    assert!(hand(&path, Some(b"{"), None).is_err());
    assert!(matches!(
        hand(&path, Some(br#"{"version":1}"#), None),
        Err(Error::Newer(1))
    ));
    let mut manifest = json!(Deck::create("A").manifest());
    let slide = json!({"file":"slides/a.py","id":"a","class":"A"});
    manifest["slides"] = json!([slide]);
    hand(&path, Some(&serde_json::to_vec(&manifest).unwrap()), None).unwrap();
    for (field, bad) in [
        ("format", json!("other")),
        ("deck_id", json!("invalid")),
        ("slides", json!([slide, slide])),
        (
            "slides",
            json!([{"id":"A","file":"slides/a.py","class":"A"}]),
        ),
        (
            "slides",
            json!([{"id":"b","file":"slides/b.py","class":"B"}]),
        ),
        ("assets", json!({"missing":"0".repeat(64)})),
    ] {
        let mut variant = manifest.clone();
        variant[field] = bad;
        assert!(
            hand(&path, Some(&serde_json::to_vec(&variant).unwrap()), None).is_err(),
            "{variant}"
        );
    }
}

#[test]
fn rejects_unsafe_paths_foreign_entries_and_bad_asset_bytes() {
    let dir = tempdir().unwrap();
    let path = dir.path().join("hand.scn");
    let mut deck = Deck::create("A");
    let manifest = serde_json::to_vec(deck.manifest()).unwrap();
    for entry in [
        "notes.txt",
        "lib/../evil.py",
        "/slides/x.py",
        "lib/x\\evil.py",
        "slides/sub/x.py",
        "slides/a.py",
        &format!("assets/{}", "0".repeat(64)),
    ] {
        assert!(
            hand(&path, Some(&manifest), Some(entry)).is_err(),
            "{entry}"
        );
    }
    for path in ["../evil.py", "/absolute.py", "sub\\file.py"] {
        assert!(deck.add_asset(path, b"x").is_err());
        assert!(deck.set_lib(path, b"x").is_err());
    }
}
