# S4 · H.264 playback in GPUI

## Question

Can Scenima present 1920 × 1080 H.264 clips smoothly at the deck frame rate, and which decoder should D9 use on each platform?

## Method

The defense deck renders at 30 fps. The stricter 60 fps test halves the frame budget from 33.33 to 16.67 ms. The fixture is ten seconds of FFmpeg testsrc2 encoded with libx264 High profile, yuv420p. Reproduce on a graphical macOS session with `sh tests/foundation/py.sh tests/risk-spikes/check_decode.py`.

The release benchmark times each call through receipt of owned, tightly packed BGRA pixels. Percentiles use nearest ranks. Total throughput excludes opening the decoder and writing the dump. AVAssetReader requests 32BGRA. FFmpeg uses frame threading and swscale. The reference is the CLI's BGRA decode of zero-based frame 300.

The player preloads one frame, then schedules by presentation timestamp against a monotonic clock. A three-frame channel limits read-ahead. Each GPUI render takes the newest due image. Presented counts unique frames submitted to GPUI, without measuring physical scanout. Late means more than one period past due. Dropped counts superseded frames plus any outstanding constant-rate slots at the deadline. Five seconds at 60 fps gives 300 due frames.

## Results

Both backends passed the protected check on the owner's Mac outside the coder sandbox. Each decoded all 600 frames. Frame error is the mean absolute difference from the CLI across B, G and R channels sampled every 997 pixels in frame 300. The limit is 12. The check prints p99 but omits the benchmark's p50, so the medians are unavailable. CPU usage was not measured.

| Backend | Decode fps | p50 ms | p99 ms | Frame error | Presented | Late | Dropped |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| AVFoundation | 1,054 | — | 2.64 | 9.7 | 297 | 0 | 4 |
| FFmpeg | 749 | — | 6.73 | 0.0 | 298 | 0 | 2 |

Presented plus dropped totaled 301 for AVFoundation and 300 for FFmpeg, both within 10% of the expected 300. AVAssetReader failed at `startReading` with OSStatus -12911 only inside the coder sandbox. An earlier sandbox run measured FFmpeg at 1,359 fps. The cause of the variance is unknown, so the table uses the same outside-sandbox run for both backends.

## Verdict

Holds. Both decoders delivered 1080p60 playback on the tested Mac with zero late frames and at most four drops in five seconds. Both p99 decode times fit within the 16.67 ms budget. AVFoundation decoded faster and FFmpeg matched the sampled reference more closely.

## Consequences for the design

- **macOS** — Use AVFoundation. It uses the OS framework and avoids redistributing codec libraries. This backend is macOS-only in Scenima.
- **Linux** — Use dynamically linked, replaceable LGPL FFmpeg shared libraries with the MP4 demuxer, native H.264 decoder and swscale. Verify pacing on Linux hardware before release. Keep FFmpeg optional for builds without the native libraries.
- **Licensing** — Homebrew FFmpeg reports `--enable-gpl`. Shipping a linked application using this build would entail GPL distribution obligations for the combined work, even with dynamic linking. Keep it for local testing. For Apache-2.0/MIT application distribution, follow [FFmpeg's licensing checklist](https://ffmpeg.org/legal.html). Disable GPL and nonfree components, audit dependencies, omit libx264 from the decoder build, provide notices, licence text and matching library source including build instructions and changes, and allow library replacement and debugging of modifications.
