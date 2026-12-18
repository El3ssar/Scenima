//! Local trust is granted explicitly by the app, never by opening a deck.
use crate::{Deck, Result};
use serde::{Deserialize, Serialize};
use std::env;
use std::fs;
use std::io::{self, ErrorKind};
use std::path::{Path, PathBuf};
use tempfile::NamedTempFile;
use uuid::Uuid;

#[derive(Clone, Debug, Deserialize, Serialize, PartialEq)]
pub struct Entry {
    pub deck_id: Uuid,
    pub executable_hash: String,
}

impl From<&Deck> for Entry {
    fn from(deck: &Deck) -> Self {
        Self {
            deck_id: deck.deck_id(),
            executable_hash: deck.executable_hash(),
        }
    }
}

pub fn home() -> io::Result<PathBuf> {
    if let Some(path) = env::var_os("SCENIMA_HOME").filter(|p| !p.is_empty()) {
        return Ok(path.into());
    }
    if cfg!(target_os = "linux")
        && let Some(data) = env::var_os("XDG_DATA_HOME")
            .map(PathBuf::from)
            .filter(|p| p.is_absolute())
    {
        return Ok(data.join("scenima"));
    }
    let base = env::home_dir().ok_or_else(|| io::Error::other("no home directory"))?;
    Ok(base.join(if cfg!(target_os = "macos") {
        "Library/Application Support/Scenima"
    } else {
        ".local/share/scenima"
    }))
}

fn read(home: &Path) -> Result<Vec<Entry>> {
    match fs::read(home.join("trust.json")) {
        Ok(data) => Ok(serde_json::from_slice(&data)?),
        Err(e) if e.kind() == ErrorKind::NotFound => Ok(Vec::new()),
        Err(e) => Err(e.into()),
    }
}

pub fn record(deck: &Deck) -> Result<Entry> {
    record_in(home()?, deck)
}

pub fn record_in(home: impl AsRef<Path>, deck: &Deck) -> Result<Entry> {
    let home = home.as_ref();
    fs::create_dir_all(home)?;
    let mut entries = read(home)?;
    let entry = Entry::from(deck);
    if !entries.contains(&entry) {
        entries.push(entry.clone());
        let mut temp = NamedTempFile::new_in(home)?;
        serde_json::to_writer_pretty(&mut temp, &entries)?;
        temp.persist(home.join("trust.json")).map_err(|e| e.error)?;
    }
    Ok(entry)
}

pub fn is_trusted(deck: &Deck) -> Result<bool> {
    is_trusted_in(home()?, deck)
}

pub fn is_trusted_in(home: impl AsRef<Path>, deck: &Deck) -> Result<bool> {
    Ok(read(home.as_ref())?.contains(&Entry::from(deck)))
}
