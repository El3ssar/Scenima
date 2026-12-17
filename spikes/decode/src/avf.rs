use super::{Decoder, Frame, pack};
use anyhow::{Context, Result, ensure};
use objc2::{
    rc::{Retained, autoreleasepool},
    runtime::AnyObject,
};
use objc2_av_foundation::{AVAssetReader, AVAssetReaderTrackOutput, AVMediaTypeVideo, AVURLAsset};
use objc2_core_media::CMSampleBuffer;
use objc2_core_video::*;
use objc2_foundation::{NSDictionary, NSNumber, NSString, NSURL};
use std::path::Path;

struct Reader {
    reader: Retained<AVAssetReader>,
    output: Retained<AVAssetReaderTrackOutput>,
    fps: f64,
}

// Local files only. Synchronous track inspection happens on the decoder thread.
#[allow(deprecated)]
pub fn open(path: &Path) -> Result<Box<dyn Decoder>> {
    let url = NSURL::fileURLWithPath(&NSString::from_str(path.to_str().context("invalid path")?));
    // SAFETY: the track belongs to this asset and the settings dictionary
    // maps the Core Video format key to a boxed pixel format code.
    autoreleasepool(|_| unsafe {
        let asset = AVURLAsset::URLAssetWithURL_options(&url, None);
        let track = asset
            .tracksWithMediaType(AVMediaTypeVideo.context("no video type")?)
            .firstObject()
            .context("no video track")?;
        let reader = AVAssetReader::assetReaderWithAsset_error(&asset)
            .map_err(|e| anyhow::anyhow!("{e:?}"))?;
        let key: &NSString = kCVPixelBufferPixelFormatTypeKey.as_ref();
        let format = NSNumber::new_u32(kCVPixelFormatType_32BGRA);
        let settings = NSDictionary::<NSString, AnyObject>::from_slices(&[key], &[&format]);
        let output = AVAssetReaderTrackOutput::assetReaderTrackOutputWithTrack_outputSettings(
            &track,
            Some(&settings),
        );
        output.setAlwaysCopiesSampleData(false);
        ensure!(reader.canAddOutput(&output), "unsupported reader output");
        reader.addOutput(&output);
        if !reader.startReading() {
            let error = reader.error().context("AVAssetReader failed to start")?;
            anyhow::bail!(
                "start failed: {error:?} underlying: {:?}",
                error.underlyingErrors().firstObject()
            );
        }
        Ok(Box::new(Reader {
            reader,
            output,
            fps: track.nominalFrameRate() as f64,
        }) as Box<dyn Decoder>)
    })
}

impl Decoder for Reader {
    fn fps(&self) -> f64 {
        self.fps
    }

    #[allow(deprecated)]
    fn next_frame(&mut self) -> Result<Option<Frame>> {
        // SAFETY: the retained output is read serially after startReading.
        autoreleasepool(|_| unsafe {
            let output: &objc2_av_foundation::AVAssetReaderOutput = self.output.as_ref();
            let Some(sample) = output.copyNextSampleBuffer() else {
                ensure!(
                    self.reader.error().is_none(),
                    "read failed: {:?}",
                    self.reader.error()
                );
                return Ok(None);
            };
            copy_frame(&sample).map(Some)
        })
    }
}

fn copy_frame(sample: &CMSampleBuffer) -> Result<Frame> {
    // SAFETY: the image buffer is retained and locked for the entire
    // slice lifetime. Only the owned copy escapes the lock.
    unsafe {
        let pts = sample.presentation_time_stamp().seconds();
        let buffer = sample.image_buffer().context("missing image")?;
        ensure!(
            CVPixelBufferGetPixelFormatType(&buffer) == kCVPixelFormatType_32BGRA,
            "expected BGRA"
        );
        let width = CVPixelBufferGetWidth(&buffer);
        let height = CVPixelBufferGetHeight(&buffer);
        let stride = CVPixelBufferGetBytesPerRow(&buffer);
        let flags = CVPixelBufferLockFlags::ReadOnly;
        ensure!(
            CVPixelBufferLockBaseAddress(&buffer, flags) == 0,
            "pixel lock failed"
        );
        let base = CVPixelBufferGetBaseAddress(&buffer);
        let frame = (!base.is_null()).then(|| {
            let data = std::slice::from_raw_parts(base.cast::<u8>(), stride * height);
            pack(data, stride, width as u32, height as u32, pts)
        });
        CVPixelBufferUnlockBaseAddress(&buffer, flags);
        frame.context("missing pixel data")
    }
}
