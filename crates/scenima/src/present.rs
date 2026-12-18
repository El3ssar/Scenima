use crate::{automation::Events, displays};
use anyhow::{Context as _, Result, ensure};
use gpui::{
    App, DisplayId, FocusHandle, KeyDownEvent, RenderImage, Window, WindowHandle, WindowOptions,
    div, img, prelude::*, rgb,
};
use scn_media::{Phase, StepPlayer};
use scn_runtime::render::Report;
use serde::Deserialize;
use serde_json::json;
use std::{
    cell::Cell,
    path::Path,
    rc::Rc,
    sync::{Arc, mpsc},
    time::{Duration, Instant},
};

#[derive(Deserialize, Clone, Copy)]
#[serde(rename_all = "lowercase")]
pub enum Key {
    Space,
    Right,
    Left,
    Escape,
}

#[derive(Clone, Default)]
pub struct Presentation(Rc<Cell<Option<WindowHandle<Show>>>>);

impl Presentation {
    pub fn handle(&self) -> Result<WindowHandle<Show>> {
        self.0.get().context("no presentation window")
    }
    pub fn open(
        &self,
        target: DisplayId,
        player: StepPlayer,
        report: Arc<Report>,
        events: Events,
        cx: &mut App,
    ) {
        if self.0.get().is_some() {
            return;
        }
        let slot = self.clone();
        let sink = events.clone();
        let opening = cx.open_window(
            WindowOptions {
                display_id: Some(target),
                ..Default::default()
            },
            move |window, cx| {
                cx.new(|cx| {
                    let focus = cx.focus_handle();
                    focus.focus(window, cx);
                    Show {
                        focus,
                        player,
                        report,
                        events: sink,
                        target,
                        slot,
                        started: false,
                        stream: None,
                        image: None,
                        error: None,
                    }
                })
            },
        );
        let slot = self.clone();
        cx.spawn(async move |cx| match opening.await {
            Err(e) => {
                events.error(e);
            }
            Ok(handle) => {
                slot.0.set(Some(handle));
                if let Err(e) = handle.update(cx, |_, window, cx| {
                    window.activate_window();
                    #[cfg(target_os = "macos")]
                    window.toggle_simple_fullscreen();
                    #[cfg(not(target_os = "macos"))]
                    window.toggle_fullscreen();
                    cx.notify();
                }) {
                    events.error(e);
                }
            }
        })
        .detach();
    }
}

struct Sample {
    time: f64,
    image: Arc<RenderImage>,
}

fn decode(path: &Path, phase: Phase, tx: &mpsc::SyncSender<Result<Sample>>) -> Result<()> {
    let backend = if cfg!(target_os = "macos") {
        "avf"
    } else {
        "ffmpeg"
    };
    let mut decoder = scn_media::open(backend, path)?;
    let mut start = None;
    loop {
        let frame = if phase == Phase::Held {
            decoder.seek_last()?
        } else if let Some(frame) = decoder.next_frame()? {
            frame
        } else {
            break;
        };
        let time = frame.pts_seconds - *start.get_or_insert(frame.pts_seconds);
        ensure!(time.is_finite(), "Invalid timestamp");
        // GPUI takes BGRA data in an RgbaImage container.
        let buffer = image::RgbaImage::from_raw(frame.width, frame.height, frame.bgra)
            .context("invalid frame size")?;
        let image = Arc::new(RenderImage::new([image::Frame::new(buffer)]));
        if tx.send(Ok(Sample { time, image })).is_err() || phase != Phase::Playing {
            break;
        }
    }
    ensure!(start.is_some(), "empty clip");
    Ok(())
}

struct Stream {
    frames: mpsc::Receiver<Result<Sample>>,
    next: Option<Sample>,
    clock: Option<Instant>,
}

pub struct Show {
    focus: FocusHandle,
    player: StepPlayer,
    report: Arc<Report>,
    events: Events,
    target: DisplayId,
    slot: Presentation,
    started: bool,
    stream: Option<Stream>,
    image: Option<Arc<RenderImage>>,
    error: Option<String>,
}

impl Drop for Show {
    fn drop(&mut self) {
        self.slot.0.set(None);
        self.events.emit(json!({"event":"present_ended"}));
    }
}

impl Show {
    fn enter(&mut self) {
        let (s, k, phase) = self.player.state();
        let path = self.report.slides[s].steps[k].clip.clone();
        let (tx, frames) = mpsc::sync_channel(3);
        // Replacing the receiver also stops any previous decoder at its next send.
        self.stream = Some(Stream {
            frames,
            next: None,
            clock: None,
        });
        std::thread::spawn(move || {
            if let Err(e) = decode(&path, phase, &tx) {
                let _ = tx.send(Err(e));
            }
        });
    }
    pub fn key(&mut self, key: Key, window: &mut Window, cx: &mut Context<Self>) {
        let old = self.player.state();
        match key {
            Key::Escape => {
                window.remove_window();
                return;
            }
            Key::Left => self.player.back(),
            Key::Space | Key::Right => self.player.advance(),
        }
        if old != self.player.state() && self.started {
            self.enter();
            cx.notify();
        }
    }
    fn announce(&self) {
        let (s, k, phase) = self.player.state();
        let slide = &self.report.slides[s];
        let state = match phase {
            Phase::First => "first",
            Phase::Playing => "playing",
            Phase::Held => "held",
        };
        self.events.emit(
            json!({"event":"step_shown","slide":slide.id,"step":slide.steps[k].name,"state":state}),
        );
    }
    fn tick(&mut self, window: &mut Window, cx: &mut Context<Self>) -> Result<()> {
        if !self.started {
            let Some(event) = displays::fullscreen(self.target, window, cx) else {
                window.request_animation_frame();
                return Ok(());
            };
            self.started = true;
            self.events.emit(event);
            self.enter();
        }
        let Some(stream) = &mut self.stream else {
            return Ok(());
        };
        let elapsed = stream
            .clock
            .map_or(Duration::ZERO, |start| start.elapsed())
            .as_secs_f64();
        let mut latest = None;
        let mut ended = false;
        loop {
            if stream.next.is_none() {
                match stream.frames.try_recv() {
                    Ok(sample) => stream.next = Some(sample?),
                    Err(mpsc::TryRecvError::Empty) => break,
                    Err(mpsc::TryRecvError::Disconnected) => {
                        ended = true;
                        break;
                    }
                }
            }
            let Some(sample) = stream.next.take_if(|f| f.time <= elapsed) else {
                break;
            };
            latest = Some(sample.image);
        }
        if let Some(image) = latest {
            if let Some(old) = self.image.replace(image) {
                cx.drop_image(old, Some(window));
            }
            if stream.clock.is_none() {
                stream.clock = Some(Instant::now());
                self.announce()
            }
        }
        if ended {
            self.stream = None;
            if self.player.state().2 == Phase::Playing {
                self.player.clip_ended();
                self.announce();
            }
        } else {
            window.request_animation_frame()
        }
        Ok(())
    }
}
impl Render for Show {
    fn render(&mut self, window: &mut Window, cx: &mut Context<Self>) -> impl IntoElement {
        if let Err(e) = self.tick(window, cx) {
            self.stream = None;
            self.error = Some(self.events.error(e));
        }
        div()
            .size_full()
            .bg(rgb(0))
            .text_color(rgb(0xffffff))
            .track_focus(&self.focus)
            .on_key_down(cx.listener(|this, event: &KeyDownEvent, window, cx| {
                let key = match event.keystroke.key.as_str() {
                    "space" => Key::Space,
                    "right" => Key::Right,
                    "left" => Key::Left,
                    "escape" => Key::Escape,
                    _ => return,
                };
                this.key(key, window, cx)
            }))
            .when_some(self.image.clone(), |view, image| {
                view.child(img(image).size_full())
            })
            .children(self.error.clone())
    }
}
