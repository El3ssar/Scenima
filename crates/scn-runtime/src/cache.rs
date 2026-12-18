use crate::VERSION;
use scn_core::{Deck, Slide};
use sha2::{Digest, Sha256};
use std::{
    fs::{self, File},
    io,
    path::{Path, PathBuf},
};
use tempfile::{Builder, TempDir};

fn field(hash: &mut Sha256, data: impl AsRef<[u8]>) {
    let bytes = data.as_ref();
    hash.update((bytes.len() as u64).to_le_bytes());
    hash.update(bytes);
}

pub(crate) struct Key(Sha256);

impl Key {
    pub fn shared(deck: &Deck, quality: &str) -> Self {
        let mut hash = Sha256::new();
        field(&mut hash, VERSION);
        field(&mut hash, quality);
        field(&mut hash, deck.theme());
        for (path, code) in deck.code() {
            if path.starts_with("lib/") {
                field(&mut hash, path);
                field(&mut hash, code);
            }
        }
        // Deck validates asset digests on open. Include logical names as well.
        field(&mut hash, b"");
        for (path, digest) in &deck.manifest().assets {
            field(&mut hash, path);
            field(&mut hash, digest);
        }
        Self(hash)
    }

    pub fn slide(&self, deck: &Deck, slide: &Slide) -> Self {
        let mut hash = self.0.clone();
        field(&mut hash, &slide.id);
        field(&mut hash, &slide.file);
        field(&mut hash, &slide.class);
        field(&mut hash, &deck.code()[&slide.file]);
        Self(hash)
    }

    pub fn file(&self, kind: &str, step: usize, extension: &str) -> String {
        let mut hash = self.0.clone();
        field(&mut hash, kind);
        field(&mut hash, (step as u64).to_le_bytes());
        format!("{}.{extension}", hex::encode(hash.finalize()))
    }
}

const PREFIX: &str = ".scn-render-";

// A process may die before it has published its locked marker.
fn abandoned(path: &Path) -> bool {
    let active = path.join("active");
    match File::open(&active) {
        Ok(lease) => lease.try_lock().is_ok(),
        Err(e) if e.kind() == io::ErrorKind::NotFound => {
            let old = path
                .metadata()
                .and_then(|m| m.modified())
                .is_ok_and(|time| time.elapsed().is_ok_and(|age| age.as_secs() >= 3600));
            old && !active.exists()
        }
        Err(_) => false,
    }
}

/// Staging stays on the cache filesystem for atomic per-job renames.
pub(crate) struct Batch {
    root: PathBuf,
    staging: TempDir,
    _lease: File,
}

impl Batch {
    pub fn new(root: &Path) -> io::Result<Self> {
        fs::create_dir_all(root)?;
        let root = root.canonicalize()?;
        for entry in fs::read_dir(&root)? {
            let entry = entry?;
            if entry.file_name().to_string_lossy().starts_with(PREFIX)
                && entry.file_type().is_ok_and(|kind| kind.is_dir())
                && abandoned(&entry.path())
            {
                let _ = fs::remove_dir_all(entry.path());
            }
        }
        let staging = Builder::new().prefix(PREFIX).tempdir_in(&root)?;
        // Publish the marker only after locking it, so a concurrent sweep
        // cannot mistake a newly created batch for an abandoned one.
        let lease = File::create_new(staging.path().join("starting"))?;
        lease.lock()?;
        fs::rename(
            staging.path().join("starting"),
            staging.path().join("active"),
        )?;
        Ok(Self {
            root,
            staging,
            _lease: lease,
        })
    }

    pub fn root(&self) -> &Path {
        &self.root
    }

    pub fn output(&self, name: &str) -> PathBuf {
        self.root.join(name)
    }

    pub fn staged_output(&self, name: &str) -> PathBuf {
        self.staging.path().join(name)
    }

    pub fn staged(&self, target: &Path) -> PathBuf {
        self.staging
            .path()
            .join(target.file_name().expect("cache file name"))
    }

    #[cfg(test)]
    pub fn scratch(&self) -> &Path {
        self.staging.path()
    }

    /// A nonempty, incomplete clips directory cannot be replaced by rename.
    /// Swap it into staging so readers see the entire replacement at once.
    pub fn replace_clips(&self, target: &Path) -> io::Result<()> {
        use rustix::fs::{CWD, RenameFlags, renameat_with};
        renameat_with(CWD, self.staged(target), CWD, target, RenameFlags::EXCHANGE)?;
        Ok(())
    }

    pub fn publish(&self, target: &Path) -> io::Result<()> {
        fs::rename(self.staged(target), target)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn staging_cleanup_preserves_active_jobs() {
        let root = tempfile::tempdir().unwrap();
        let active = Batch::new(root.path()).unwrap();
        let abandoned = root.path().join(format!("{PREFIX}abandoned"));
        fs::create_dir(&abandoned).unwrap();
        fs::write(abandoned.join("active"), []).unwrap();
        let _next = Batch::new(root.path()).unwrap();
        assert!(active.scratch().exists());
        assert!(!abandoned.exists());
    }

    #[test]
    fn sweep_allows_time_to_create_the_marker() {
        let root = tempfile::tempdir().unwrap();
        for marker in [false, true] {
            let path = root.path().join(format!("{PREFIX}starting-{marker}"));
            fs::create_dir(&path).unwrap();
            if marker {
                fs::write(path.join("starting"), []).unwrap();
            }
            let _fresh = Batch::new(root.path()).unwrap();
            assert!(path.exists());
            File::open(&path)
                .unwrap()
                .set_modified(std::time::UNIX_EPOCH)
                .unwrap();
            let _later = Batch::new(root.path()).unwrap();
            assert!(!path.exists());
        }
    }

    #[test]
    fn keys_follow_slide_and_shared_inputs_only() {
        let dir = tempfile::tempdir().unwrap();
        let mut deck = Deck::create("Key tests");
        let source = dir.path().join("first.py");
        fs::write(&source, "class First(Slide): pass\n").unwrap();
        let slide = deck.import_slide(&source).unwrap().remove(0);
        let key = |deck: &Deck| Key::shared(deck, "draft").slide(deck, &slide);
        let frame = |deck: &Deck| key(deck).file("frame", 0, "png");
        let original = frame(&deck);
        assert_ne!(original, key(&deck).file("frame", 1, "png"));
        assert_ne!(original, key(&deck).file("clips", 0, "png"));
        assert_ne!(
            original,
            Key::shared(&deck, "final")
                .slide(&deck, &slide)
                .file("frame", 0, "png")
        );
        let other = dir.path().join("other.py");
        fs::write(&other, "class Other(Slide): pass\n").unwrap();
        deck.import_slide(other).unwrap();
        assert_eq!(frame(&deck), original);
        fs::write(&source, "class First(Slide): pass\n# edit").unwrap();
        deck.import_slide(source).unwrap();
        let edited = frame(&deck);
        assert_ne!(edited, original);
        deck.set_lib("nested/common.py", b"pass".to_vec()).unwrap();
        let lib = frame(&deck);
        assert_ne!(lib, edited);
        deck.add_asset("images/test.bin", vec![1]).unwrap();
        let asset = frame(&deck);
        assert_ne!(asset, lib);
        deck.set_theme("[colors]\n".into()).unwrap();
        assert_ne!(frame(&deck), asset);
    }
}
