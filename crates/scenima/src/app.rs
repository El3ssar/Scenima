use crate::{
    automation::Events,
    canvas::{self, Selection, Update, Visible},
    present::Presentation,
};
use anyhow::{Context as _, Result, ensure};
use gpui::{Context, DisplayId, FocusHandle, Task, Window};
use scn_core::{Deck, known};
use scn_runtime::render::{Description, Report};
use serde_json::json;
use std::{
    collections::HashMap,
    path::{Path, PathBuf},
    sync::{Arc, Mutex},
};

pub const CODE_NOTICE: &str =
    "This deck runs Python code on this Mac. Open decks only from people you trust.";

pub struct Editor {
    pub focus: FocusHandle,
    pub events: Events,
    pub presentation: Presentation,
    pub display: Option<DisplayId>,
    pub status: String,
    pub path: Option<PathBuf>,
    pub notice_visible: bool,
    pub slides: Vec<Description>,
    pub selection: Selection,
    pub frames: HashMap<Selection, PathBuf>,
    pub announced: bool,
    visible: Visible,
    report: Option<Arc<Report>>,
    pending: Option<DisplayId>,
    rendering: Option<Task<()>>,
}

impl Editor {
    pub fn new(events: Events, window: &mut Window, cx: &mut Context<Self>) -> Self {
        let focus = cx.focus_handle();
        focus.focus(window, cx);
        Self {
            focus,
            events,
            presentation: Presentation::default(),
            display: None,
            status: "Create a deck or open a .scn file".into(),
            path: None,
            notice_visible: false,
            slides: vec![],
            selection: Selection::default(),
            frames: HashMap::new(),
            announced: false,
            visible: Visible::default(),
            report: None,
            pending: None,
            rendering: None,
        }
    }

    pub fn fail(&mut self, error: anyhow::Error, cx: &mut Context<Self>) {
        self.status = self.events.error(error);
        cx.notify();
    }

    pub fn create(&mut self, path: PathBuf, title: String, cx: &mut Context<Self>) -> Result<()> {
        let deck = Deck::create(title);
        self.write_deck(&deck, &path)?;
        Self::remember(&deck);
        self.notice_visible = false;
        self.load(path, deck, None, cx);
        Ok(())
    }

    fn write_deck(&self, deck: &Deck, path: &Path) -> Result<()> {
        let cache = known::home()?.join("cache");
        let renders = scn_runtime::render::save_with_renders(deck, &cache, path)?;
        self.events.emit(json!({
            "event":"deck_saved", "path":path, "renders":renders.len()
        }));
        Ok(())
    }

    pub fn save(&self) -> Result<()> {
        let path = self.path.as_deref().context("Open a deck first")?;
        self.write_deck(&Deck::open(path)?, path)
    }

    fn remember(deck: &Deck) -> bool {
        known::home()
            .map_err(scn_core::Error::from)
            .and_then(|home| known::remember(&home, deck.deck_id()))
            .unwrap_or_else(|error| {
                // A broken local history must not prevent opening a deck.
                tracing::warn!(%error, "Could not remember deck");
                true
            })
    }

    pub fn open(&mut self, path: PathBuf, cx: &mut Context<Self>) -> Result<()> {
        let deck = Deck::open(&path)?;
        let deck_id = deck.deck_id();
        self.notice_visible = Self::remember(&deck);
        self.load(path, deck, None, cx);
        if self.notice_visible {
            self.events.emit(json!({
                "event":"code_notice", "deck_id":deck_id, "text":CODE_NOTICE
            }));
        }
        Ok(())
    }

    pub fn dismiss_notice(&mut self, cx: &mut Context<Self>) -> Result<()> {
        ensure!(self.notice_visible, "No notice is showing");
        self.notice_visible = false;
        self.events.emit(json!({"event":"notice_dismissed"}));
        cx.notify();
        Ok(())
    }

    pub fn import(&mut self, file: PathBuf, cx: &mut Context<Self>) -> Result<()> {
        let path = self.path.clone().context("Open a deck first")?;
        let mut deck = Deck::open(&path)?;
        let added = deck.import_slide(file)?;
        let id = added.first().context("No slide found")?.id.clone();
        self.write_deck(&deck, &path)?;
        self.load(path, deck, Some(id), cx);
        Ok(())
    }

    fn load(
        &mut self,
        path: PathBuf,
        deck: Deck,
        selected: Option<String>,
        cx: &mut Context<Self>,
    ) {
        self.path = Some(path);
        // Dropping the previous receiver detaches its results from this deck.
        self.rendering = None;
        self.pending = None;
        self.report = None;
        self.frames.clear();
        self.slides = deck
            .manifest()
            .slides
            .iter()
            .map(|s| Description {
                id: s.id.clone(),
                ..Description::default()
            })
            .collect();
        self.selection = (
            selected
                .or_else(|| self.slides.first().map(|s| s.id.clone()))
                .unwrap_or_default(),
            0,
        );
        self.visible = Arc::new(Mutex::new(self.selection.clone()));
        self.announced = false;
        self.events.forget("deck_ready");
        self.events.forget("frame_shown");
        self.events.emit(json!({
            "event":"deck_opened",
            "deck_id":deck.deck_id(),
            "slides":self.slides.iter().map(|s|&s.id).collect::<Vec<_>>()
        }));
        if self.slides.is_empty() {
            self.status = "Import a Python slide to get started".into();
        } else {
            self.status = "Loading slides…".into();
            let visible = self.visible.clone();
            let (tx, rx) = async_channel::unbounded();
            std::thread::spawn(move || {
                if let Err(e) = canvas::render(deck, visible, &tx) {
                    let _ = tx.send_blocking(Err(e));
                }
            });
            self.rendering = Some(cx.spawn(async move |this, cx| {
                while let Ok(update) = rx.recv().await {
                    if this
                        .update(cx, |editor, cx| {
                            if let Err(e) = update.and_then(|u| editor.receive(u, cx)) {
                                editor.pending = None;
                                editor.fail(e, cx);
                            }
                            cx.notify();
                        })
                        .is_err()
                    {
                        break;
                    }
                }
            }));
        }
        cx.notify();
    }
    fn receive(&mut self, update: Update, cx: &mut Context<Self>) -> Result<()> {
        match update {
            Update::Installing => {
                self.status = "Preparing Python · Installing the runtime if needed…".into();
            }
            Update::Started(pid) => {
                self.events
                    .emit(json!({"event":"worker_started","pid":pid}));
                self.status = "Loading slides…".into();
            }
            Update::Loaded(index, slide) => {
                self.slides[index] = slide;
                self.status = "Rendering frames and clips…".into();
            }
            Update::Frame(key, path) => {
                self.frames.insert(key, path);
            }
            Update::Ready(report) => {
                self.report = Some(Arc::new(report));
                self.status = "Ready".into();
                self.events.emit(json!({"event":"deck_ready"}));
                if let Some(target) = self.pending.take() {
                    self.present(target, cx)?
                }
            }
        }
        Ok(())
    }
    pub fn select(&mut self, key: Selection, cx: &mut Context<Self>) -> Result<()> {
        let slide = self
            .slides
            .iter()
            .find(|s| s.id == key.0)
            .context("unknown slide")?;
        ensure!(
            slide.steps.is_empty() || key.1 < slide.steps.len(),
            "unknown step"
        );
        self.events.forget("frame_shown");
        self.announced = false;
        self.selection = key.clone();
        *self.visible.lock().unwrap() = key;
        cx.notify();
        Ok(())
    }
    pub fn present(&mut self, target: DisplayId, cx: &mut Context<Self>) -> Result<()> {
        if self.slides.is_empty() {
            self.events
                .emit(json!({"event":"present_refused","reason":"The deck has no slides"}));
            return Ok(());
        }
        ensure!(cx.find_display(target).is_some(), "unknown display");
        if let Some(report) = &self.report {
            let player = canvas::player(report)?;
            self.presentation
                .open(target, player, report.clone(), self.events.clone(), cx);
        } else {
            ensure!(
                self.rendering.as_ref().is_some_and(|task| !task.is_ready()),
                "Presentation unavailable. Reopen the deck to retry rendering."
            );
            self.pending = Some(target);
            self.status = "Preparing presentation…".into();
            cx.notify();
        }
        Ok(())
    }
}
