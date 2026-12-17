use anyhow::{Result, bail};
use std::path::Path;

#[cfg(target_os = "macos")]
mod avf;
#[cfg(feature = "ffmpeg")]
mod ffmpeg;

pub struct Frame {
    pub width: u32,
    pub height: u32,
    pub bgra: Vec<u8>,
    pub pts_seconds: f64,
}

pub trait Decoder {
    fn fps(&self) -> f64;
    fn next_frame(&mut self) -> Result<Option<Frame>>;
}

pub fn open(backend: &str, path: &Path) -> Result<Box<dyn Decoder>> {
    match (backend, path) {
        #[cfg(target_os = "macos")]
        ("avf", file) => avf::open(file),
        #[cfg(feature = "ffmpeg")]
        ("ffmpeg", file) => ffmpeg::open(file),
        _ => bail!("unknown or unavailable decoder: {backend}"),
    }
}

#[cfg(any(target_os = "macos", feature = "ffmpeg", test))]
fn pack(data: &[u8], stride: usize, width: u32, height: u32, pts_seconds: f64) -> Frame {
    let row = width as usize * 4;
    let len = row * height as usize;
    let bgra = if stride == row {
        data[..len].to_vec()
    } else {
        let mut bytes = Vec::with_capacity(len);
        for line in data.chunks_exact(stride).take(height as usize) {
            bytes.extend_from_slice(&line[..row]);
        }
        bytes
    };
    Frame {
        width,
        height,
        bgra,
        pts_seconds,
    }
}

#[test]
fn strips_padding() {
    let frame = pack(&[1, 2, 3, 4, 0, 0, 5, 6, 7, 8, 0, 0], 6, 1, 2, 0.5);
    assert_eq!(frame.bgra, [1, 2, 3, 4, 5, 6, 7, 8]);
}
