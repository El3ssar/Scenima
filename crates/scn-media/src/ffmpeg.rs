use super::{Decoder, Error as DecodeError, Frame, drain_last, frame::pack};
use ffmpeg_next::{self as av, Error, frame::Video, software::scaling};
use std::path::Path;

struct Reader {
    input: av::format::context::Input,
    stream: usize,
    decoder: av::decoder::Video,
    scaler: scaling::Context,
    output: Video,
    time_base: f64,
    fps: f64,
}

pub fn open(path: &Path) -> Result<Box<dyn Decoder>, DecodeError> {
    av::init()?;
    let input = av::format::input(path)?;
    let video = input
        .streams()
        .best(av::media::Type::Video)
        .ok_or(DecodeError::Invalid("no video track"))?;
    let mut codec = av::codec::context::Context::from_parameters(video.parameters())?;
    codec.set_threading(av::codec::threading::Config::kind(
        av::codec::threading::Type::Frame,
    ));
    let decoder = codec.decoder().video()?;
    let scaler = scaling::Context::get(
        decoder.format(),
        decoder.width(),
        decoder.height(),
        av::format::Pixel::BGRA,
        decoder.width(),
        decoder.height(),
        scaling::flag::Flags::BILINEAR,
    )?;
    Ok(Box::new(Reader {
        stream: video.index(),
        time_base: video.time_base().into(),
        fps: video.avg_frame_rate().into(),
        input,
        decoder,
        scaler,
        output: Video::empty(),
    }))
}

impl Decoder for Reader {
    fn fps(&self) -> f64 {
        self.fps
    }

    fn seek_last(&mut self) -> Result<Frame, DecodeError> {
        // Container timestamps are in microseconds. Seek to a keyframe
        // at or before the final second, including for single-frame clips.
        let target = self.input.duration().saturating_sub(1_000_000).max(0);
        self.input.seek(target, ..target)?;
        self.decoder.flush();
        drain_last(self)
    }

    fn next_frame(&mut self) -> Result<Option<Frame>, DecodeError> {
        let mut decoded = Video::empty();
        loop {
            match self.decoder.receive_frame(&mut decoded) {
                Ok(()) => {
                    let pts = decoded
                        .timestamp()
                        .ok_or(DecodeError::Invalid("missing timestamp"))?
                        as f64
                        * self.time_base;
                    self.scaler.run(&decoded, &mut self.output)?;
                    let out = &self.output;
                    return Ok(Some(pack(
                        out.data(0),
                        out.stride(0),
                        out.width(),
                        out.height(),
                        pts,
                    )));
                }
                Err(Error::Eof) => return Ok(None),
                Err(Error::Other { errno }) if errno == av::error::EAGAIN => (),
                Err(err) => return Err(err.into()),
            }
            // Drain delayed B-frames after the final packet.
            let mut packet = av::Packet::empty();
            match packet.read(&mut self.input) {
                Ok(()) if packet.stream() == self.stream => self.decoder.send_packet(&packet)?,
                Ok(()) => continue,
                Err(Error::Eof) => self.decoder.send_eof()?,
                Err(err) => return Err(err.into()),
            }
        }
    }
}
