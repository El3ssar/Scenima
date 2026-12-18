use super::{Decoder, Error, Frame, drain_last, frame::pack};
use objc2::{
    rc::{Retained, autoreleasepool},
    runtime::AnyObject,
};
use objc2_av_foundation::{AVAssetReader, AVAssetReaderTrackOutput, AVMediaTypeVideo, AVURLAsset};
use objc2_core_media::{CMSampleBuffer, CMTime, CMTimeRange};
use objc2_core_video::*;
use objc2_foundation::{NSDictionary, NSNumber, NSString, NSURL};
use std::path::Path;

struct Reader {
    asset: Retained<AVURLAsset>,
    reader: Retained<AVAssetReader>,
    output: Retained<AVAssetReaderTrackOutput>,
    fps: f64,
}

// Local files only. Synchronous track inspection happens on the decoder thread.
#[allow(deprecated)]
pub fn open(path: &Path) -> Result<Box<dyn Decoder>, Error> {
    let path = path.to_str().ok_or(Error::Invalid("invalid path"))?;
    let asset = autoreleasepool(|_| {
        let url = NSURL::fileURLWithPath(&NSString::from_str(path));
        // SAFETY: no options dictionary is supplied.
        unsafe { AVURLAsset::URLAssetWithURL_options(&url, None) }
    });
    Ok(Box::new(start(asset, false)?))
}

#[allow(deprecated)]
fn start(asset: Retained<AVURLAsset>, tail: bool) -> Result<Reader, Error> {
    // SAFETY: the track belongs to this asset and the settings dictionary
    // maps the Core Video format key to a boxed pixel format code.
    autoreleasepool(|_| unsafe {
        let track = asset
            .tracksWithMediaType(AVMediaTypeVideo.ok_or(Error::Invalid("no video type"))?)
            .firstObject()
            .ok_or(Error::Invalid("no video track"))?;
        let reader = AVAssetReader::assetReaderWithAsset_error(&asset)
            .map_err(|e| Error::Reader(format!("{e:?}")))?;
        if tail {
            let duration = asset.duration();
            if duration.seconds() > 1.0 {
                let second = CMTime::new(1, 1);
                reader.setTimeRange(CMTimeRange::new(duration.subtract(second), second));
            }
        }
        let key: &NSString = kCVPixelBufferPixelFormatTypeKey.as_ref();
        let format = NSNumber::new_u32(kCVPixelFormatType_32BGRA);
        let settings = NSDictionary::<NSString, AnyObject>::from_slices(&[key], &[&format]);
        let output = AVAssetReaderTrackOutput::assetReaderTrackOutputWithTrack_outputSettings(
            &track,
            Some(&settings),
        );
        output.setAlwaysCopiesSampleData(false);
        if !reader.canAddOutput(&output) {
            return Err(Error::Invalid("unsupported reader output"));
        }
        reader.addOutput(&output);
        if !reader.startReading() {
            return Err(Error::Reader(format!("{:?}", reader.error())));
        }
        Ok(Reader {
            asset,
            reader,
            output,
            fps: track.nominalFrameRate() as f64,
        })
    })
}

impl Decoder for Reader {
    fn fps(&self) -> f64 {
        self.fps
    }

    #[allow(deprecated)]
    fn seek_last(&mut self) -> Result<Frame, Error> {
        // AVAssetReader time ranges can only be set before reading.
        // SAFETY: the reader is exclusively accessed on this thread.
        unsafe { self.reader.cancelReading() };
        *self = start(self.asset.clone(), true)?;
        drain_last(self)
    }

    #[allow(deprecated)]
    fn next_frame(&mut self) -> Result<Option<Frame>, Error> {
        // SAFETY: the retained output is read serially after startReading.
        autoreleasepool(|_| unsafe {
            let output: &objc2_av_foundation::AVAssetReaderOutput = self.output.as_ref();
            let Some(sample) = output.copyNextSampleBuffer() else {
                if let Some(error) = self.reader.error() {
                    return Err(Error::Reader(format!("{error:?}")));
                }
                return Ok(None);
            };
            copy_frame(&sample).map(Some)
        })
    }
}

fn copy_frame(sample: &CMSampleBuffer) -> Result<Frame, Error> {
    // SAFETY: the image buffer is retained and locked for the entire
    // slice lifetime. Only the owned copy escapes the lock.
    unsafe {
        let pts = sample.presentation_time_stamp().seconds();
        let buffer = sample
            .image_buffer()
            .ok_or(Error::Invalid("missing image"))?;
        if CVPixelBufferGetPixelFormatType(&buffer) != kCVPixelFormatType_32BGRA {
            return Err(Error::Invalid("expected BGRA"));
        }
        let width = CVPixelBufferGetWidth(&buffer);
        let height = CVPixelBufferGetHeight(&buffer);
        let stride = CVPixelBufferGetBytesPerRow(&buffer);
        let flags = CVPixelBufferLockFlags::ReadOnly;
        if CVPixelBufferLockBaseAddress(&buffer, flags) != 0 {
            return Err(Error::Invalid("pixel lock failed"));
        }
        let base = CVPixelBufferGetBaseAddress(&buffer);
        let frame = (!base.is_null()).then(|| {
            let data = std::slice::from_raw_parts(base.cast::<u8>(), stride * height);
            pack(data, stride, width as u32, height as u32, pts)
        });
        CVPixelBufferUnlockBaseAddress(&buffer, flags);
        frame.ok_or(Error::Invalid("missing pixel data"))
    }
}
