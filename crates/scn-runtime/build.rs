use sha2::{Digest, Sha256};
use std::{
    env, fs,
    path::{Path, PathBuf},
};

fn collect(dir: &Path, paths: &mut Vec<PathBuf>) {
    for entry in fs::read_dir(dir).unwrap() {
        let entry = entry.unwrap();
        let name = entry.file_name();
        let name = name.to_string_lossy();
        if name == "__pycache__"
            || name.starts_with('.')
            || name.ends_with(".pyc")
            || name.ends_with('~')
            || (name.starts_with('#') && name.ends_with('#'))
        {
            continue;
        }
        let path = entry.path();
        if path.is_dir() {
            collect(&path, paths);
        } else {
            paths.push(path);
        }
    }
}

fn main() {
    let python = Path::new("../../python").canonicalize().unwrap();
    let package = python.join("scenima/scenima");
    println!("cargo:rerun-if-changed={}", package.display());
    let mut paths = Vec::new();
    collect(&package, &mut paths);
    paths.sort();
    let mut files = Vec::new();
    for name in ["pyproject.toml", "uv.lock", ".python-version"] {
        let path = python.join("runtime").join(name);
        println!("cargo:rerun-if-changed={}", path.display());
        files.push((PathBuf::from(name), path));
    }
    for path in paths {
        files.push((
            Path::new("src/scenima").join(path.strip_prefix(&package).unwrap()),
            path,
        ));
    }

    let mut hash = Sha256::new();
    let mut code = String::from("const FILES: &[(&str, &[u8])] = &[\n");
    for (name, path) in files {
        let bytes = fs::read(&path).unwrap();
        // Frame each entry so renames and changes at file boundaries invalidate the cache.
        hash.update(name.to_str().unwrap());
        hash.update([0]);
        hash.update((bytes.len() as u64).to_le_bytes());
        hash.update(bytes);
        code.push_str(&format!("({name:?}, include_bytes!({path:?})),\n"));
    }
    let version = hex::encode(&hash.finalize()[..8]);
    code.push_str(&format!("];\npub const VERSION: &str = {version:?};\n"));
    fs::write(
        PathBuf::from(env::var_os("OUT_DIR").unwrap()).join("embedded.rs"),
        code,
    )
    .unwrap();
}
