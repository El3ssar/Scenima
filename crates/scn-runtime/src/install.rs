use crate::Error;
use std::{
    env, fs,
    path::{Path, PathBuf},
    process::Stdio,
};

include!(concat!(env!("OUT_DIR"), "/embedded.rs"));

pub fn home() -> Result<PathBuf, Error> {
    scn_core::trust::home().map_err(|_| Error::Home)
}

#[derive(Clone, Debug)]
pub struct Runtime {
    pub root: PathBuf,
    /// True only for the invocation that completed the installation.
    pub installed: bool,
}

impl Runtime {
    pub fn venv(&self) -> PathBuf {
        self.root.join("venv")
    }

    pub fn python(&self) -> PathBuf {
        self.venv().join("bin/python")
    }

    fn complete(&self) -> bool {
        fs::read_to_string(self.root.join(".installed"))
            .as_deref()
            .ok()
            == Some(VERSION)
            && self.python().is_file()
            && FILES.iter().all(|(name, _)| self.root.join(name).is_file())
    }
}

pub fn install(home: impl AsRef<Path>) -> Result<Runtime, Error> {
    let root = std::path::absolute(home)?.join("runtime").join(VERSION);
    fs::create_dir_all(&root)?;
    let lock = fs::File::options()
        .create(true)
        .append(true)
        .open(root.join(".install.lock"))?;
    lock.lock()?;
    let mut runtime = Runtime {
        root,
        installed: false,
    };
    if runtime.complete() {
        return Ok(runtime);
    }
    let root = &runtime.root;
    tracing::info!(version = VERSION, "installing Python runtime");
    let marker = root.join(".installed");
    if marker.try_exists()? {
        fs::remove_file(&marker)?;
    }
    for (name, bytes) in FILES {
        let path = root.join(name);
        fs::create_dir_all(path.parent().unwrap())?;
        fs::write(path, bytes)?;
    }
    let mut uv = PathBuf::from(env::var_os("SCENIMA_UV").unwrap_or_else(|| "uv".into()));
    if uv.components().count() > 1 {
        uv = std::path::absolute(uv)?;
    }
    let status = crate::path::command(uv)
        .args(["sync", "--frozen"])
        .current_dir(root)
        .env("UV_PROJECT_ENVIRONMENT", runtime.venv())
        .stdout(Stdio::null())
        .status()
        .map_err(Error::Uv)?;
    if !status.success() {
        return Err(Error::Sync(status));
    }
    fs::metadata(runtime.python())?;
    fs::write(marker, VERSION)?;
    runtime.installed = true;
    Ok(runtime)
}

#[cfg(test)]
mod tests {
    use super::*;
    use sha2::{Digest, Sha256};
    use std::process::Command;

    #[test]
    fn home_ignores_empty_override_and_relative_data_dir() {
        // Isolate environment changes from other test threads.
        if env::var_os("SCN_RUNTIME_HOME_TEST").is_none() {
            let status = Command::new(env::current_exe().unwrap())
                .args([
                    "--exact",
                    "install::tests::home_ignores_empty_override_and_relative_data_dir",
                ])
                .env("SCN_RUNTIME_HOME_TEST", "1")
                .env("SCENIMA_HOME", "")
                .env("XDG_DATA_HOME", "relative")
                .env("HOME", "/example")
                .status()
                .unwrap();
            assert!(status.success());
            return;
        }
        let expected = if cfg!(target_os = "macos") {
            "/example/Library/Application Support/Scenima"
        } else {
            "/example/.local/share/scenima"
        };
        assert_eq!(home().unwrap(), Path::new(expected));
    }

    #[test]
    fn embedded_files_include_runtime_and_sources_without_bytecode() {
        for required in [
            "pyproject.toml",
            "uv.lock",
            ".python-version",
            "src/scenima/__init__.py",
            "src/scenima/worker.py",
        ] {
            assert!(
                FILES.iter().any(|(name, _)| *name == required),
                "{required}"
            );
        }
        for (name, _) in FILES {
            assert!(!name.ends_with(".pyc"), "{name}");
            assert!(!name.contains("__pycache__/"), "{name}");
            assert!(!name.contains("/."), "{name}");
        }
    }

    #[test]
    fn version_covers_embedded_files() {
        let mut hash = Sha256::new();
        for (name, bytes) in FILES {
            hash.update(name.as_bytes());
            hash.update([0]);
            hash.update((bytes.len() as u64).to_le_bytes());
            hash.update(bytes);
        }
        assert_eq!(VERSION, &hex::encode(hash.finalize())[..16]);
    }

    #[test]
    fn marker_requires_a_complete_tree_and_matching_version() {
        let dir = tempfile::tempdir().unwrap();
        let runtime = Runtime {
            root: dir.path().to_owned(),
            installed: false,
        };
        let marker = runtime.root.join(".installed");
        fs::write(&marker, VERSION).unwrap();
        assert!(!runtime.complete());
        for path in FILES
            .iter()
            .map(|(name, _)| runtime.root.join(name))
            .chain([runtime.python()])
        {
            fs::create_dir_all(path.parent().unwrap()).unwrap();
            fs::write(path, []).unwrap();
        }
        assert!(runtime.complete());
        fs::write(&marker, "partial").unwrap();
        assert!(!runtime.complete());
        fs::remove_file(marker).unwrap();
        assert!(!runtime.complete());
    }
}
