//! Deck IDs seen by this installation of Scenima.
use crate::Result;
use std::collections::BTreeSet;
use std::env;
use std::fs;
use std::io::{self, ErrorKind};
use std::path::{Path, PathBuf};
use tempfile::NamedTempFile;
use uuid::Uuid;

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

fn read(home: &Path) -> Result<BTreeSet<Uuid>> {
    match fs::read(home.join("known.json")) {
        Ok(data) => Ok(serde_json::from_slice(&data)?),
        Err(e) if e.kind() == ErrorKind::NotFound => Ok(BTreeSet::new()),
        Err(e) => Err(e.into()),
    }
}

pub fn is_known(home: &Path, id: Uuid) -> Result<bool> {
    Ok(read(home)?.contains(&id))
}

/// Returns true only for the first visit to this deck in this home.
pub fn remember(home: &Path, id: Uuid) -> Result<bool> {
    fs::create_dir_all(home)?;
    // Serialize read-modify-write across app instances, even as known.json is replaced.
    let lock = fs::File::options()
        .create(true)
        .append(true)
        .open(home.join("known.lock"))?;
    lock.lock()?;
    let mut ids = read(home)?;
    if !ids.insert(id) {
        return Ok(false);
    }
    let mut temp = NamedTempFile::new_in(home)?;
    serde_json::to_writer_pretty(&mut temp, &ids)?;
    temp.persist(home.join("known.json")).map_err(|e| e.error)?;
    Ok(true)
}

#[cfg(test)]
mod tests {
    use super::*;
    use tempfile::tempdir;

    #[test]
    fn missing_store_is_empty() -> Result<()> {
        let dir = tempdir()?;
        let home = dir.path().join("new");
        assert!(!is_known(&home, Uuid::nil())?);
        assert!(!home.exists());
        Ok(())
    }

    #[test]
    fn remembers_sorted_unique_ids() -> Result<()> {
        let dir = tempdir()?;
        let home = dir.path();
        let first = Uuid::from_u128(1);
        let second = Uuid::from_u128(2);
        assert!(remember(home, second)?);
        assert!(remember(home, first)?);
        assert!(!remember(home, second)?);
        assert!(is_known(home, first)?);
        let ids: Vec<String> = serde_json::from_slice(&fs::read(home.join("known.json"))?)?;
        assert_eq!(ids, [first.to_string(), second.to_string()]);
        Ok(())
    }

    #[test]
    fn replaces_store_atomically() -> Result<()> {
        let dir = tempdir()?;
        let home = dir.path();
        let first = Uuid::from_u128(1);
        let second = Uuid::from_u128(2);
        remember(home, first)?;
        let previous = fs::File::open(home.join("known.json"))?;
        remember(home, second)?;
        assert_eq!(serde_json::from_reader::<_, Vec<Uuid>>(previous)?, [first]);
        assert!(is_known(home, second)?);
        Ok(())
    }
}
