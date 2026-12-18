//! Window-independent presentation and local step clip decoding.
use std::path::Path;

#[cfg(target_os = "macos")]
mod avf;
#[cfg(feature = "ffmpeg")]
mod ffmpeg;
mod frame;
mod player;

pub use frame::Frame;
pub use player::{Phase, Step, StepPlayer};

#[derive(Debug, thiserror::Error)]
pub enum Error {
    #[error("unknown or unavailable decoder: {0}")]
    Unavailable(String),
    #[error("{0}")]
    Invalid(&'static str),
    #[cfg(target_os = "macos")]
    #[error("AVAssetReader failed: {0}")]
    Reader(String),
    #[cfg(feature = "ffmpeg")]
    #[error(transparent)]
    Ffmpeg(#[from] ffmpeg_next::Error),
}

pub trait Decoder {
    fn fps(&self) -> f64;
    fn next_frame(&mut self) -> Result<Option<Frame>, Error>;
    /// Return the final presentation frame, leaving the decoder at EOF.
    fn seek_last(&mut self) -> Result<Frame, Error>;
}

pub fn open(backend: &str, path: &Path) -> Result<Box<dyn Decoder>, Error> {
    match (backend, path) {
        #[cfg(target_os = "macos")]
        ("avf", file) => avf::open(file),
        #[cfg(feature = "ffmpeg")]
        ("ffmpeg", file) => ffmpeg::open(file),
        _ => Err(Error::Unavailable(backend.to_owned())),
    }
}

// Seek into the tail, then drain in presentation order. Duration alone
// cannot identify the exact last sample, especially with reordered frames.
#[cfg(any(target_os = "macos", feature = "ffmpeg"))]
fn drain_last(reader: &mut dyn Decoder) -> Result<Frame, Error> {
    let mut last = reader.next_frame()?.ok_or(Error::Invalid("empty clip"))?;
    while let Some(frame) = reader.next_frame()? {
        last = frame;
    }
    Ok(last)
}
