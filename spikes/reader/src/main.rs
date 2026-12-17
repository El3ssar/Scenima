use serde::Serialize;
use spike_reader::Vocabulary;
use std::{
    collections::BTreeMap,
    env,
    error::Error,
    fs, io,
    path::{Path, PathBuf},
};

#[derive(Default, Serialize)]
struct Summary {
    language: String,
    files: usize,
    statements: usize,
    tier1: usize,
    tier2: usize,
    tier3: usize,
    locked: BTreeMap<String, usize>,
}

fn collect(path: &Path, files: &mut Vec<PathBuf>) -> io::Result<()> {
    if path.metadata()?.is_dir() {
        for entry in fs::read_dir(path)? {
            let entry = entry?;
            if !entry.file_type()?.is_symlink() {
                collect(&entry.path(), files)?;
            }
        }
    } else if path.extension().is_some_and(|ext| ext == "py") {
        files.push(path.into());
    }
    Ok(())
}

fn main() -> Result<(), Box<dyn Error>> {
    let args: Vec<_> = env::args().skip(1).collect();
    let usage = "spike-reader statements|summary --lang deck|manim --vocab FILE PATH...";
    let [command, lang_flag, lang, vocab_flag, vocab_file, paths @ ..] = args.as_slice() else {
        return Err(usage.into());
    };
    if !matches!(command.as_str(), "statements" | "summary")
        || lang_flag != "--lang"
        || !matches!(lang.as_str(), "deck" | "manim")
        || vocab_flag != "--vocab"
        || paths.is_empty()
    {
        return Err(usage.into());
    }
    let tables: BTreeMap<String, Vocabulary> = toml::from_str(&fs::read_to_string(vocab_file)?)?;
    let vocab = tables.get(lang).ok_or("Missing language table")?;
    let mut files = Vec::new();
    for path in paths {
        collect(Path::new(path), &mut files)?;
    }
    files.sort();
    let mut summary = Summary {
        language: lang.clone(),
        files: files.len(),
        ..Default::default()
    };
    for file in files {
        for row in vocab.statements(&file.to_string_lossy(), &fs::read_to_string(&file)?)? {
            if command == "statements" {
                println!("{}", serde_json::to_string(&row)?);
                continue;
            }
            summary.statements += 1;
            match row.tier {
                1 => summary.tier1 += 1,
                2 => summary.tier2 += 1,
                _ => {
                    summary.tier3 += 1;
                    *summary.locked.entry(row.construct).or_default() += 1;
                }
            }
        }
    }
    if command == "summary" {
        println!("{}", serde_json::to_string(&summary)?);
    }
    Ok(())
}
