//! Offline HTML presentations built from a trusted deck's final renders.
mod html;

use scn_core::{Deck, trust};
use scn_runtime::{
    Pool, install,
    render::{Options, Quality, Renderer},
};
use serde::Serialize;
use serde_json::json;
use std::{
    io,
    path::{Path, PathBuf},
    time::Duration,
};

#[derive(Debug, thiserror::Error)]
pub enum Error {
    #[error("cannot export an untrusted deck")]
    Untrusted,
    #[error("HTML output would overwrite the source deck")]
    SameFile,
    #[error("step list changed during rendering")]
    StepsChanged,
    #[error(transparent)]
    Deck(#[from] scn_core::Error),
    #[error(transparent)]
    Runtime(#[from] scn_runtime::Error),
    #[error(transparent)]
    Json(#[from] serde_json::Error),
    #[error(transparent)]
    Io(#[from] io::Error),
}

#[derive(Debug, Serialize)]
pub struct Report {
    pub path: PathBuf,
    pub bytes: u64,
    pub videos: usize,
}

/// Check and extract the same in-memory snapshot, even if the source changes.
pub fn export_html(source: &Path, output: &Path, home: &Path) -> Result<Report, Error> {
    let deck = Deck::open(source)?;
    if !trust::is_trusted_in(home, &deck)? {
        return Err(Error::Untrusted);
    }
    if output.try_exists()? && source.canonicalize()? == output.canonicalize()? {
        return Err(Error::SameFile);
    }

    let dir = tempfile::tempdir()?;
    deck.extract(dir.path())?;
    let pool = Pool::new(install(home)?, 1)?;
    let timeout = Duration::from_secs(300);
    let mut loaded = pool.call("deck.load", json!({"dir": dir.path()}), timeout)?;
    let slides = serde_json::from_value(loaded["slides"].take())?;
    let options = Options {
        quality: Quality::Final,
        ..Options::default()
    };
    let rendered =
        Renderer::new(&pool, home.join("cache"), timeout).render(&deck, dir.path(), options)?;
    html::write(output, &deck.manifest().title, slides, &rendered.slides)
}
