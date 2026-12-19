//! Offline HTML presentations built from a deck's final renders.
mod html;

use scn_core::Deck;
use scn_runtime::render::{Options, Quality, Renderer};
use serde::Serialize;
use std::{
    io,
    path::{Path, PathBuf},
    time::Duration,
};

#[derive(Debug, thiserror::Error)]
pub enum Error {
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

/// Render and export the same in-memory snapshot, even if the source changes.
pub fn export_html(source: &Path, output: &Path, home: &Path) -> Result<Report, Error> {
    let deck = Deck::open(source)?;
    if output.try_exists()? && source.canonicalize()? == output.canonicalize()? {
        return Err(Error::SameFile);
    }

    let cache = home.join("cache");
    // Stored renders only save time: if restoring them fails, render as usual.
    if let Err(err) = scn_runtime::render::restore_renders(&deck, &cache) {
        tracing::warn!("could not restore the deck's stored renders: {err}");
    }
    let dir = tempfile::tempdir()?;
    deck.extract(dir.path())?;
    let options = Options {
        quality: Quality::Final,
        ..Options::default()
    };
    let rendered =
        Renderer::new(home, cache, Duration::from_secs(300)).render(&deck, dir.path(), options)?;
    let slides = serde_json::from_value(serde_json::to_value(&rendered.descriptions)?)?;
    html::write(output, &deck.manifest().title, slides, &rendered.slides)
}
