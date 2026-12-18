use scn_core::{Deck, Error, RenderSource};
use serde_json::json;
use std::collections::BTreeMap;
use std::fs::{self, File};
use std::io::Write;
use std::path::Path;
use tempfile::tempdir;
use zip::{CompressionMethod, DateTime, ZipArchive, ZipWriter, write::FileOptions};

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
        zip.start_file(
            name,
            FileOptions::default()
                .compression_method(CompressionMethod::Stored)
                .last_modified_time(DateTime::from_date_and_time(2021, 5, 6, 7, 8, 10).unwrap())
                .unix_permissions(0o600),
        )?;
        zip.write_all(b"x")?;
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
        hand(&path, Some(br#"{"version":2}"#), None),
        Err(Error::Newer(2))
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

#[test]
fn v0_opens_and_saves_as_v1() {
    let dir = tempdir().unwrap();
    let path = dir.path().join("old.scn");
    let mut manifest = json!(Deck::create("Old").manifest());
    manifest["version"] = json!(0);
    let deck = hand(&path, Some(&serde_json::to_vec(&manifest).unwrap()), None).unwrap();
    assert_eq!(deck.manifest().version, 0);
    assert_eq!(deck.render_names().count(), 0);
    deck.save(&path).unwrap();
    let upgraded = Deck::open(path).unwrap();
    assert_eq!(upgraded.manifest().version, 1);
    assert_eq!(upgraded.deck_id(), deck.deck_id());
    assert_eq!(upgraded.executable_hash(), deck.executable_hash());
}

#[test]
fn renders_round_trip_and_can_be_selected_or_replaced() {
    let dir = tempdir().unwrap();
    let path = dir.path().join("deck.scn");
    let cache = dir.path().join("cache");
    let mut deck = Deck::create("Renders");
    deck.add_asset("data", b"asset").unwrap();
    let key = "a".repeat(64);
    let clip = "9".repeat(64);
    let names = [
        format!("{key}.clips/{clip}.mp4"),
        format!("{key}.clips/opening.png"),
        format!("{key}.clips/same_start.json"),
        format!("{key}.json"),
        format!("{key}.png"),
    ];
    let mut sources = BTreeMap::new();
    for (i, name) in names.iter().enumerate() {
        let file = cache.join(name);
        fs::create_dir_all(file.parent().unwrap()).unwrap();
        fs::write(&file, [i as u8, 0xff]).unwrap();
        sources.insert(name.clone(), RenderSource::File(file));
    }
    deck.save_with_renders(&path, &sources).unwrap();
    let before = fs::read(&path).unwrap();
    let mut loaded = Deck::open(&path).unwrap();
    assert_eq!(loaded.executable_hash(), deck.executable_hash());
    assert!(loaded.render_names().eq(names.iter().map(String::as_str)));
    for (i, name) in names.iter().enumerate() {
        assert_eq!(loaded.read_render(name).unwrap(), [i as u8, 0xff]);
    }
    let worker = dir.path().join("worker");
    loaded.extract(&worker).unwrap();
    assert!(!worker.join("renders").exists());
    loaded.save(&path).unwrap();
    assert_eq!(fs::read(&path).unwrap(), before);

    let replacement = dir.path().join("frame");
    fs::write(&replacement, b"new").unwrap();
    let selected = BTreeMap::from([
        (names[0].clone(), RenderSource::Stored),
        (names[4].clone(), RenderSource::File(replacement)),
    ]);
    loaded.save_with_renders(&path, &selected).unwrap();
    let edited = Deck::open(&path).unwrap();
    assert!(
        edited
            .render_names()
            .eq(selected.keys().map(String::as_str))
    );
    assert_eq!(edited.read_render(&names[0]).unwrap(), [0, 0xff]);
    assert_eq!(edited.read_render(&names[4]).unwrap(), b"new");
    assert!(edited.read_render(&names[1]).is_err());
    loaded.rebuild("Fresh");
    assert_eq!(loaded.render_names().count(), 0);
}

#[test]
fn raw_copy_normalizes_headers_and_preserves_the_original_crc() {
    let dir = tempdir().unwrap();
    let path = dir.path().join("hand.scn");
    let manifest = serde_json::to_vec(Deck::create("A").manifest()).unwrap();
    let name = format!("renders/{}.png", "a".repeat(64));
    hand(&path, Some(&manifest), Some(&name)).unwrap();

    // A deliberately wrong CRC distinguishes raw copying from hashing the bytes again.
    let mut bytes = fs::read(&path).unwrap();
    let (local, central) = {
        let mut zip = ZipArchive::new(std::io::Cursor::new(&bytes)).unwrap();
        let file = zip.by_name(&name).unwrap();
        (
            file.header_start() as usize,
            file.central_header_start() as usize,
        )
    };
    let crc = 0x12345678_u32;
    bytes[local + 14..local + 18].copy_from_slice(&crc.to_le_bytes());
    bytes[central + 16..central + 20].copy_from_slice(&crc.to_le_bytes());
    fs::write(&path, bytes).unwrap();
    let deck = Deck::open(&path).unwrap();
    assert!(deck.read_render(&name[8..]).is_err());
    deck.save(&path).unwrap();

    let bytes = fs::read(path).unwrap();
    let mut zip = ZipArchive::new(std::io::Cursor::new(&bytes)).unwrap();
    let file = zip.by_name(&name).unwrap();
    assert_eq!(file.compression(), CompressionMethod::Stored);
    assert_eq!(file.crc32(), crc);
    assert_eq!(file.last_modified().datepart(), 33);
    assert_eq!(file.last_modified().timepart(), 0);
    assert_eq!(file.unix_mode().unwrap() & 0o7777, 0o644);
    assert!(file.extra_data().is_empty());
    let local = file.header_start() as usize;
    assert_eq!(&bytes[local + 10..local + 14], &[0, 0, 33, 0]);
    assert_eq!(&bytes[local + 14..local + 18], &crc.to_le_bytes());
    assert_eq!(&bytes[local + 28..local + 30], &[0, 0]);
    assert_eq!(bytes[file.data_start() as usize], b'x');
}

#[test]
fn rejects_other_render_names_on_read_and_write() {
    let dir = tempdir().unwrap();
    let path = dir.path().join("hand.scn");
    let deck = Deck::create("A");
    let manifest = serde_json::to_vec(deck.manifest()).unwrap();
    let key = "a".repeat(64);
    let file = dir.path().join("cache");
    fs::write(&file, b"x").unwrap();
    for name in [
        "notes.txt".into(),
        "../x.png".into(),
        format!("{key}.mp4"),
        format!("{key}.clips/evil.py"),
        format!("{key}.clips/{key}.clips/opening.png"),
        format!("{key}.clips/{}.mp4", "A".repeat(64)),
        format!("{key}.clips/opening.json"),
        format!("{key}.clips/same_start.png"),
        format!("{key}.clips\\opening.png"),
        format!("{}.png", "A".repeat(64)),
        format!("{}.json", "a".repeat(63)),
        format!("{key}a.png"),
        format!("{key}.png/extra"),
    ] {
        let entry = format!("renders/{name}");
        assert!(
            hand(&path, Some(&manifest), Some(&entry)).is_err(),
            "{entry}"
        );
        let sources = BTreeMap::from([(name, RenderSource::File(file.clone()))]);
        assert!(deck.save_with_renders(&path, &sources).is_err(), "{entry}");
    }
}

#[test]
fn rejects_duplicate_or_compressed_renders_and_missing_sources() {
    let dir = tempdir().unwrap();
    let path = dir.path().join("deck.scn");
    let deck = Deck::create("A");
    let name = format!("{}.json", "a".repeat(64));
    let entry = format!("renders/{name}");
    let sources = BTreeMap::from([(name, RenderSource::Stored)]);
    assert!(deck.save_with_renders(&path, &sources).is_err());
    assert!(!path.exists());

    for (count, method) in [
        (1, CompressionMethod::Deflated),
        (2, CompressionMethod::Stored),
    ] {
        deck.save(&path).unwrap();
        let file = File::options().read(true).write(true).open(&path).unwrap();
        let mut zip = ZipWriter::new_append(file).unwrap();
        for _ in 0..count {
            zip.start_file(&entry, FileOptions::default().compression_method(method))
                .unwrap();
            zip.write_all(b"{}").unwrap();
        }
        zip.finish().unwrap();
        assert!(Deck::open(&path).is_err());
    }
}
