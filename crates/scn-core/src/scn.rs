use crate::manifest::{VERSION, check_ids, check_path, slide_classes};
use crate::{Error, Manifest, Result, Slide};
use sha2::{Digest, Sha256};
use std::collections::BTreeMap;
use std::fs::{self, File};
use std::io::{self, Cursor, Read, Write};
use std::path::{Path, PathBuf};
use std::sync::Arc;
use tempfile::NamedTempFile;
use uuid::Uuid;
use zip::{CompressionMethod, DateTime, ZipArchive, ZipWriter, write::FileOptions};

const DEFAULT_THEME: &str = r##"[colors]
BG = "#FFFFFF"
INK = "#14213D"
TEXT = "#2B2D42"
MUTED = "#8D99AE"

[fonts]
BODY = "Avenir Next"
"##;

/// Source for a render keyed by its cache-relative name.
#[derive(Debug)]
pub enum RenderSource {
    Stored,
    File(PathBuf),
}

type RenderArchive = ZipArchive<Cursor<Arc<[u8]>>>;

#[derive(Debug)]
struct Renders {
    indices: BTreeMap<String, usize>,
    archive: RenderArchive,
}

fn check_render(name: &str) -> Result<()> {
    fn key(s: &str) -> bool {
        s.len() == 64
            && s.bytes()
                .all(|b| b.is_ascii_digit() || matches!(b, b'a'..=b'f'))
    }

    let valid = match name.split_once('/') {
        None => name
            .strip_suffix(".json")
            .or_else(|| name.strip_suffix(".png"))
            .is_some_and(key),
        Some((dir, file)) => {
            dir.strip_suffix(".clips").is_some_and(key)
                && (matches!(file, "opening.png" | "same_start.json")
                    || file.strip_suffix(".mp4").is_some_and(key))
        }
    };
    if !valid {
        return Err(Error::Invalid(format!("unexpected render {name}")));
    }
    Ok(())
}

#[derive(Debug)]
pub struct Deck {
    manifest: Manifest,
    theme: String,
    // Full archive paths, including code not referenced by the manifest.
    code: BTreeMap<String, Vec<u8>>,
    blobs: BTreeMap<String, Vec<u8>>,
    renders: Option<Renders>,
}

fn digest(bytes: &[u8]) -> String {
    hex::encode(Sha256::digest(bytes))
}

fn check_code(path: &str) -> Result<()> {
    check_path(path)?;
    if let Some(stem) = path.strip_suffix(".py")
        && (stem
            .strip_prefix("slides/")
            .is_some_and(|s| !s.is_empty() && !s.contains('/'))
            || stem.strip_prefix("lib/").is_some_and(|s| !s.is_empty()))
    {
        return Ok(());
    }
    Err(Error::Invalid(format!("unexpected entry {path}")))
}

impl Deck {
    pub fn create(title: impl Into<String>) -> Self {
        Self {
            manifest: Manifest {
                assets: BTreeMap::new(),
                deck_id: Uuid::new_v4(),
                format: "scn".into(),
                slides: Vec::new(),
                title: title.into(),
                version: VERSION,
            },
            theme: DEFAULT_THEME.into(),
            code: BTreeMap::new(),
            blobs: BTreeMap::new(),
            renders: None,
        }
    }

    pub fn deck_id(&self) -> Uuid {
        self.manifest.deck_id
    }
    pub fn manifest(&self) -> &Manifest {
        &self.manifest
    }
    pub fn theme(&self) -> &str {
        &self.theme
    }
    pub fn code(&self) -> &BTreeMap<String, Vec<u8>> {
        &self.code
    }

    pub fn set_theme(&mut self, theme: String) -> Result<()> {
        toml::from_str::<toml::Table>(&theme)?;
        self.theme = theme;
        Ok(())
    }

    pub fn executable_hash(&self) -> String {
        let mut hash = Sha256::new();
        for (path, bytes) in &self.code {
            hash.update(path.as_bytes());
            hash.update([0]);
            hash.update((bytes.len() as u64).to_le_bytes());
            hash.update(bytes);
        }
        hex::encode(hash.finalize())
    }

    pub fn import_slide(&mut self, path: impl AsRef<Path>) -> Result<Vec<Slide>> {
        let path = path.as_ref();
        let name = path
            .file_name()
            .and_then(|n| n.to_str())
            .ok_or_else(|| Error::Invalid("invalid slide filename".into()))?;
        let file = format!("slides/{name}");
        check_code(&file)?;
        let stem = name
            .strip_suffix(".py")
            .unwrap_or(name)
            .to_ascii_lowercase();
        let source = fs::read_to_string(path)?;
        let added: Vec<_> = slide_classes(&source)?
            .into_iter()
            .enumerate()
            .map(|(i, class)| Slide {
                class,
                file: file.clone(),
                id: if i == 0 {
                    stem.clone()
                } else {
                    format!("{stem}_{}", i + 1)
                },
            })
            .collect();
        let slides = &mut self.manifest.slides;
        check_ids(slides.iter().filter(|s| s.file != file).chain(&added))?;
        slides.retain(|s| s.file != file);
        slides.extend_from_slice(&added);
        self.code.insert(file, source.into_bytes());
        Ok(added)
    }

    pub fn set_lib(&mut self, rel: &str, bytes: impl Into<Vec<u8>>) -> Result<()> {
        let path = format!("lib/{rel}");
        check_code(&path)?;
        self.code.insert(path, bytes.into());
        Ok(())
    }

    pub fn add_asset(&mut self, logical: &str, bytes: impl Into<Vec<u8>>) -> Result<String> {
        check_path(logical)?;
        let bytes = bytes.into();
        let hash = digest(&bytes);
        let assets = &mut self.manifest.assets;
        if let Some(old) = assets.insert(logical.into(), hash.clone())
            && !assets.values().any(|h| h == &old)
        {
            self.blobs.remove(&old);
        }
        self.blobs.insert(hash.clone(), bytes);
        Ok(hash)
    }

    pub fn open(path: impl AsRef<Path>) -> Result<Self> {
        let mut zip = ZipArchive::new(Cursor::new(fs::read(path)?))?;
        let directory_start = if zip.is_empty() {
            return Err(Error::Invalid("missing manifest.json".into()));
        } else {
            zip.by_index_raw(0)?.central_header_start()
        };
        let mut indices = BTreeMap::new();
        let mut headers = Vec::new();
        let mut entries = BTreeMap::new();
        for i in 0..zip.len() {
            let mut entry = zip.by_index(i)?;
            let name = entry.name().to_owned();
            check_path(&name)?;
            if let Some(render) = name.strip_prefix("renders/") {
                check_render(render)?;
                if entry.compression() != CompressionMethod::Stored
                    || entry.compressed_size() != entry.size()
                    || entry
                        .data_start()
                        .checked_add(entry.size())
                        .is_none_or(|end| end > directory_start)
                {
                    return Err(Error::Invalid(format!("invalid stored entry {name}")));
                }
                if indices.insert(render.to_owned(), i).is_some() {
                    return Err(Error::Invalid(format!("duplicate entry {name}")));
                }
                headers.push(entry.central_header_start() as usize);
                continue;
            }
            if entries.contains_key(&name) {
                return Err(Error::Invalid(format!("duplicate entry {name}")));
            }
            let mut data = Vec::new();
            entry.read_to_end(&mut data)?;
            entries.insert(name, data);
        }
        let mut required = |key: &str| {
            entries
                .remove(key)
                .ok_or_else(|| Error::Invalid(format!("missing {key}")))
        };
        let manifest = Manifest::parse(&required("manifest.json")?)?;
        let theme = String::from_utf8(required("theme.toml")?)
            .map_err(|_| Error::Invalid("theme is not UTF-8".into()))?;
        let editor: serde_json::Value = serde_json::from_slice(&required("editor.json")?)?;
        if editor != serde_json::json!({}) {
            return Err(Error::Invalid("expected empty editor sidecar".into()));
        }
        toml::from_str::<toml::Table>(&theme)?;
        let mut code = BTreeMap::new();
        let mut blobs = BTreeMap::new();
        for (path, bytes) in entries {
            if let Some(hash) = path.strip_prefix("assets/") {
                if hash != digest(&bytes) {
                    return Err(Error::Invalid(format!("asset hash mismatch: {path}")));
                }
                blobs.insert(hash.to_owned(), bytes);
            } else {
                check_code(&path)?;
                code.insert(path, bytes);
            }
        }
        for slide in &manifest.slides {
            if !slide.file.starts_with("slides/")
                || !code.contains_key(&slide.file)
                || slide.class.trim().is_empty()
            {
                return Err(Error::Invalid(format!(
                    "invalid slide reference {}",
                    slide.file
                )));
            }
        }
        for (logical, hash) in &manifest.assets {
            if !blobs.contains_key(hash) {
                return Err(Error::Invalid(format!("missing asset {logical}")));
            }
        }
        let renders = if indices.is_empty() {
            None
        } else {
            // zip 0.6 raw_copy_file rebuilds both headers without extras, but
            // inherits the central directory timestamp and permissions. Normalize
            // those fields in our private snapshot before zip parses it again.
            // Zero external attributes select the writer's regular-file 0100644
            // default (explicit unix_permissions would strip the file type).
            let mut bytes = zip.into_inner().into_inner();
            for offset in headers {
                bytes[offset + 12..offset + 16].copy_from_slice(&[0, 0, 33, 0]); // DOS epoch
                bytes[offset + 38..offset + 42].fill(0);
            }
            Some(Renders {
                indices,
                archive: ZipArchive::new(Cursor::new(Arc::from(bytes)))?,
            })
        };
        Ok(Self {
            manifest,
            theme,
            code,
            blobs,
            renders,
        })
    }

    /// Sorted cache-relative names, without the renders/ prefix.
    pub fn render_names(&self) -> impl Iterator<Item = &str> {
        self.renders
            .iter()
            .flat_map(|r| r.indices.keys().map(String::as_str))
    }

    pub fn read_render(&self, name: &str) -> Result<Vec<u8>> {
        let (mut archive, index) = self.stored_render(name)?;
        let mut bytes = Vec::new();
        archive.by_index(index)?.read_to_end(&mut bytes)?;
        Ok(bytes)
    }

    fn stored_render(&self, name: &str) -> Result<(RenderArchive, usize)> {
        let missing = || Error::Invalid(format!("missing render {name}"));
        let renders = self.renders.as_ref().ok_or_else(missing)?;
        let index = renders.indices.get(name).ok_or_else(missing)?;
        Ok((renders.archive.clone(), *index))
    }

    pub fn save(&self, path: impl AsRef<Path>) -> Result<()> {
        let renders = self
            .render_names()
            .map(|name| (name.to_owned(), RenderSource::Stored))
            .collect();
        self.save_with_renders(path, &renders)
    }

    /// Save exactly the selected renders, leaving this deck's snapshot unchanged.
    pub fn save_with_renders(
        &self,
        path: impl AsRef<Path>,
        renders: &BTreeMap<String, RenderSource>,
    ) -> Result<()> {
        let path = path.as_ref();
        let temp = NamedTempFile::new_in(path.parent().unwrap_or(Path::new(".")))?;
        let mut zip = ZipWriter::new(temp);
        let options = FileOptions::default()
            .compression_method(CompressionMethod::Deflated)
            .last_modified_time(DateTime::default())
            .unix_permissions(0o644);
        let mut write = |name: &str, bytes: &[u8]| -> Result<()> {
            zip.start_file(name, options)?;
            zip.write_all(bytes)?;
            Ok(())
        };
        let mut manifest = self.manifest.clone();
        manifest.version = VERSION;
        write("manifest.json", &serde_json::to_vec_pretty(&manifest)?)?;
        write("theme.toml", self.theme.as_bytes())?;
        write("editor.json", b"{}")?;
        for prefix in ["slides/", "lib/"] {
            for (name, bytes) in &self.code {
                if name.starts_with(prefix) {
                    write(name, bytes)?;
                }
            }
        }
        for (hash, bytes) in &self.blobs {
            write(&format!("assets/{hash}"), bytes)?;
        }
        for (name, source) in renders {
            check_render(name)?;
            match source {
                RenderSource::Stored => {
                    let (mut archive, index) = self.stored_render(name)?;
                    zip.raw_copy_file(archive.by_index_raw(index)?)?;
                }
                RenderSource::File(file) => {
                    zip.start_file(
                        format!("renders/{name}"),
                        options.compression_method(CompressionMethod::Stored),
                    )?;
                    io::copy(&mut File::open(file)?, &mut zip)?;
                }
            }
        }
        zip.finish()?.persist(path).map_err(|e| e.error)?;
        Ok(())
    }

    /// Require a fresh worker directory so stale Python files cannot be imported.
    pub fn extract(&self, dir: impl AsRef<Path>) -> Result<()> {
        let dir = dir.as_ref();
        fs::create_dir_all(dir)?;
        if dir.is_symlink() || fs::read_dir(dir)?.next().is_some() {
            return Err(Error::Invalid("worker directory must be empty".into()));
        }
        for name in ["assets", "slides", "lib"] {
            fs::create_dir(dir.join(name))?;
        }
        let write = |name: &str, bytes: &[u8]| -> Result<()> {
            let path = dir.join(name);
            if let Some(parent) = path.parent() {
                fs::create_dir_all(parent)?;
            }
            File::create_new(path)?.write_all(bytes)?;
            Ok(())
        };
        write("manifest.json", &serde_json::to_vec_pretty(&self.manifest)?)?;
        write("theme.toml", self.theme.as_bytes())?;
        write("editor.json", b"{}")?;
        for (name, bytes) in &self.code {
            write(name, bytes)?;
        }
        for (logical, hash) in &self.manifest.assets {
            write(&format!("assets/{logical}"), &self.blobs[hash])?;
        }
        Ok(())
    }

    pub fn rebuild(&mut self, title: impl Into<String>) {
        let id = self.deck_id();
        *self = Self::create(title);
        self.manifest.deck_id = id;
    }
}
