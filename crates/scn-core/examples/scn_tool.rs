use scn_core::{Deck, trust};
use serde_json::{Value, json};
use std::fs;
use std::path::{Path, PathBuf};

type Result<T> = std::result::Result<T, Box<dyn std::error::Error>>;

fn files(dir: &Path, recursive: bool) -> Result<Vec<PathBuf>> {
    let mut paths = Vec::new();
    if dir.try_exists()? {
        for entry in fs::read_dir(dir)? {
            let entry = entry?;
            let kind = entry.file_type()?;
            if kind.is_file() {
                paths.push(entry.path());
            } else if recursive && kind.is_dir() {
                paths.extend(files(&entry.path(), true)?);
            }
        }
        paths.sort();
    }
    Ok(paths)
}

fn build(src: &Path, out: &Path, title: Option<&str>) -> Result<Value> {
    if !src.is_dir() {
        return Err("expected a source directory".into());
    }
    let title = title
        .or_else(|| src.file_name()?.to_str())
        .unwrap_or("Untitled");
    let mut deck = if out.try_exists()? {
        let mut deck = Deck::open(out)?;
        deck.rebuild(title);
        deck
    } else {
        Deck::create(title)
    };
    let theme = src.join("theme.toml");
    if theme.try_exists()? {
        deck.set_theme(fs::read_to_string(theme)?)?;
    }
    for path in files(&src.join("slides"), false)? {
        if path.extension().is_some_and(|ext| ext == "py") {
            deck.import_slide(path)?;
        }
    }
    for folder in ["lib", "assets"] {
        let root = src.join(folder);
        for path in files(&root, true)? {
            let rel = path.strip_prefix(&root)?.to_str().ok_or("non-UTF-8 path")?;
            if folder == "assets" {
                deck.add_asset(rel, fs::read(&path)?)?;
            } else if rel.ends_with(".py") {
                deck.set_lib(rel, fs::read(&path)?)?;
            }
        }
    }
    deck.save(out)?;
    Ok(json!({"path":out,"deck_id":deck.deck_id()}))
}

fn run(args: &[&str]) -> Result<Value> {
    match args {
        ["create", out, "--title", title] => {
            let deck = Deck::create(*title);
            deck.save(out)?;
            Ok(json!({"path":out,"deck_id":deck.deck_id()}))
        }
        ["build", src, out] => build(Path::new(src), Path::new(out), None),
        ["build", src, out, "--title", title] => build(Path::new(src), Path::new(out), Some(title)),
        ["import-slide", path, file] => {
            let mut deck = Deck::open(path)?;
            let added = deck.import_slide(file)?;
            deck.save(path)?;
            Ok(json!({"added":added}))
        }
        ["set-lib", path, rel, src] => {
            let mut deck = Deck::open(path)?;
            deck.set_lib(rel, fs::read(src)?)?;
            deck.save(path)?;
            Ok(json!({"path":format!("lib/{rel}")}))
        }
        ["add-asset", path, logical, src] => {
            let mut deck = Deck::open(path)?;
            let hash = deck.add_asset(logical, fs::read(src)?)?;
            deck.save(path)?;
            Ok(json!({"logical":logical,"sha256":hash}))
        }
        ["info", path] => {
            let deck = Deck::open(path)?;
            let lib: Vec<_> = deck
                .code()
                .keys()
                .filter(|n| n.starts_with("lib/"))
                .collect();
            let m = deck.manifest();
            Ok(json!({
                "deck_id":m.deck_id,"title":m.title,"version":m.version,
                "slides":m.slides,"lib":lib,"assets":m.assets,
                "theme":deck.theme(),"executable_hash":deck.executable_hash()
            }))
        }
        ["extract", path, dir] => {
            Deck::open(path)?.extract(dir)?;
            Ok(json!({"dir":dir}))
        }
        ["resave", path, out] => {
            Deck::open(path)?.save(out)?;
            Ok(json!({"path":out}))
        }
        ["trust", path, "--home", home] => Ok(serde_json::to_value(trust::record_in(
            home,
            &Deck::open(path)?,
        )?)?),
        _ => Err("invalid scn_tool command or arguments".into()),
    }
}

fn main() {
    let args: Vec<_> = std::env::args().skip(1).collect();
    match run(&args.iter().map(String::as_str).collect::<Vec<_>>()) {
        Ok(value) => println!("{value}"),
        Err(error) => {
            eprintln!("{error}");
            std::process::exit(1);
        }
    }
}
