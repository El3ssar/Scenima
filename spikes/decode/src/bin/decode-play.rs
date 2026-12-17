use anyhow::{Context as _, Result, ensure};
use gpui::{
    AppContext, Context, IntoElement, Render, RenderImage, Styled, Window, WindowOptions, img,
};
use serde_json::json;
use spike_decode::Frame;
use std::{
    path::Path,
    sync::{
        Arc,
        mpsc::{self, Receiver, SyncSender},
    },
    time::Instant,
};

struct Scheduled {
    due: f64,
    period: f64,
    image: Arc<RenderImage>,
}

fn produce(backend: &str, file: &Path, tx: &SyncSender<Result<Scheduled>>) -> Result<()> {
    let mut offset = 0.;
    loop {
        let mut decoder = spike_decode::open(backend, file)?;
        let period = decoder.fps().recip();
        ensure!(period.is_finite() && period > 0., "invalid frame rate");
        let mut first = None;
        let mut end = offset;
        while let Some(Frame {
            width,
            height,
            bgra,
            pts_seconds,
        }) = decoder.next_frame()?
        {
            ensure!(pts_seconds.is_finite(), "invalid presentation time");
            let due = offset + (pts_seconds - *first.get_or_insert(pts_seconds));
            end = due + period;
            // GPUI expects BGRA bytes despite image's RGBA container type.
            let buffer =
                image::RgbaImage::from_raw(width, height, bgra).context("invalid frame size")?;
            let image = Arc::new(RenderImage::new([image::Frame::new(buffer)]));
            if tx.send(Ok(Scheduled { due, period, image })).is_err() {
                return Ok(());
            }
        }
        ensure!(end > offset, "empty or invalid clip");
        offset = end;
    }
}

struct Player {
    backend: String,
    seconds: f64,
    queue: Receiver<Result<Scheduled>>,
    pending: Option<Scheduled>,
    current: Option<Arc<RenderImage>>,
    start: Option<Instant>,
    presented: usize,
    late: usize,
    dropped: usize,
    finished: bool,
    next_due: f64,
    period: f64,
}

impl Player {
    fn new(
        backend: String,
        seconds: f64,
        queue: Receiver<Result<Scheduled>>,
        first: Scheduled,
    ) -> Self {
        Self {
            backend,
            seconds,
            queue,
            period: first.period,
            pending: Some(first),
            current: None,
            start: None,
            presented: 0,
            late: 0,
            dropped: 0,
            finished: false,
            next_due: 0.,
        }
    }

    fn advance(&mut self, elapsed: f64) -> Option<Scheduled> {
        // Retain the newest due frame and one future frame. Never wait on the UI thread.
        let mut newest = None;
        loop {
            if self.pending.is_none() {
                match self.queue.try_recv() {
                    Ok(Ok(frame)) => self.pending = Some(frame),
                    Ok(Err(err)) => panic!("decode failed: {err:#}"),
                    Err(mpsc::TryRecvError::Empty) => break,
                    Err(mpsc::TryRecvError::Disconnected) => panic!("decoder stopped"),
                }
            }
            let Some(frame) = self.pending.take_if(|f| f.due <= elapsed) else {
                break;
            };
            if newest.replace(frame).is_some() {
                self.dropped += 1;
            }
        }
        if let Some(frame) = newest {
            self.presented += 1;
            self.late += usize::from(elapsed > frame.due + frame.period);
            self.next_due = frame.due + frame.period;
            return Some(frame);
        }
        None
    }

    fn total_dropped(&self) -> usize {
        // Count any remaining constant-rate slots if the decoder stalled.
        let remaining = ((self.seconds - self.next_due) / self.period - 1e-8).ceil() as usize;
        self.dropped + remaining
    }
}

impl Render for Player {
    fn render(&mut self, window: &mut Window, cx: &mut Context<Self>) -> impl IntoElement {
        let elapsed = self
            .start
            .get_or_insert_with(Instant::now)
            .elapsed()
            .as_secs_f64();
        if elapsed >= self.seconds {
            if !self.finished {
                self.finished = true;
                println!(
                    "{}",
                    json!({"backend":self.backend,"presented":self.presented,
                "late":self.late,"dropped":self.total_dropped(),"fps":self.presented as f64/self.seconds})
                );
                cx.quit();
            }
        } else {
            if let Some(frame) = self.advance(elapsed)
                && let Some(old) = self.current.replace(frame.image)
            {
                cx.drop_image(old, Some(window));
            }
            window.request_animation_frame();
        }
        img(self.current.clone().expect("first frame preloaded")).size_full()
    }
}

fn main() -> Result<()> {
    let mut args = pico_args::Arguments::from_env();
    let backend: String = args.value_from_str("--backend")?;
    let seconds: f64 = args.value_from_str("--seconds")?;
    let file: std::path::PathBuf = args.free_from_str()?;
    ensure!(
        args.finish().is_empty() && seconds.is_finite() && seconds > 0.,
        "expected --backend NAME --seconds S FILE"
    );
    let (tx, queue) = mpsc::sync_channel(3);
    let name = backend.clone();
    std::thread::spawn(move || {
        if let Err(err) = produce(&name, &file, &tx) {
            let _ = tx.send(Err(err));
        }
    });
    let first = queue.recv()??;
    let player = Player::new(backend, seconds, queue, first);
    gpui_platform::application().run(move |cx| {
        let opening = cx.open_window(WindowOptions::default(), move |_, cx| cx.new(|_| player));
        cx.spawn(async move |cx| {
            opening.await.expect("could not open player window");
            cx.update(|cx| cx.activate(true));
        })
        .detach();
    });
    Ok(())
}

#[test]
fn counts_skips_late_frames_and_decoder_stalls() {
    let (tx, queue) = mpsc::sync_channel(3);
    let frame = |due| Scheduled {
        due,
        period: 0.1,
        image: Arc::new(RenderImage::new([image::Frame::new(
            image::RgbaImage::new(1, 1),
        )])),
    };
    let mut player = Player::new("test".into(), 0.6, queue, frame(0.));
    tx.send(Ok(frame(0.1))).unwrap();
    tx.send(Ok(frame(0.2))).unwrap();
    assert_eq!(player.advance(0.).unwrap().due, 0.);
    assert!(player.advance(0.05).is_none());
    assert_eq!(player.advance(0.21).unwrap().due, 0.2);
    tx.send(Ok(frame(0.3))).unwrap();
    assert_eq!(player.advance(0.45).unwrap().due, 0.3);
    assert_eq!((player.presented, player.late, player.dropped), (3, 1, 1));
    assert_eq!(player.total_dropped(), 3);
}
