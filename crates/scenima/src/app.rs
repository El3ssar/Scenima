use crate::{
    automation::Events,
    canvas::{self, Selection, Update, Visible},
    present::Presentation,
};
use anyhow::{Context as _, Result, ensure};
use gpui::{Context, DisplayId, FocusHandle, Task, Window};
use scn_core::{Deck, trust};
use scn_runtime::render::{Description, Report};
use serde_json::json;
use std::{
    collections::HashMap,
    path::PathBuf,
    sync::{Arc, Mutex},
};

pub struct Editor {
    pub focus: FocusHandle,
    pub events: Events,
    pub presentation: Presentation,
    pub display: Option<DisplayId>,
    pub status: String,
    pub path: Option<PathBuf>,
    pub trusted: bool,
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
            trusted: false,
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
        self.save(path, Deck::create(title), None, cx)
    }
    pub fn open(&mut self, path: PathBuf, cx: &mut Context<Self>) -> Result<()> {
        let deck = Deck::open(&path)?;
        self.load(path, deck, None, cx)
    }
    pub fn import(&mut self, file: PathBuf, cx: &mut Context<Self>) -> Result<()> {
        ensure!(self.trusted, "Import requires a trusted deck");
        let path = self.path.clone().context("Open a deck first")?;
        let mut deck = Deck::open(&path)?;
        ensure!(
            trust::is_trusted(&deck)?,
            "Deck changed on disk. Reopen it before importing."
        );
        let added = deck.import_slide(file)?;
        let id = added.first().context("No slide found")?.id.clone();
        self.save(path, deck, Some(id), cx)
    }
    fn save(
        &mut self,
        path: PathBuf,
        deck: Deck,
        selected: Option<String>,
        cx: &mut Context<Self>,
    ) -> Result<()> {
        deck.save(&path)?;
        trust::record(&deck)?;
        self.load(path, deck, selected, cx)
    }
    fn load(
        &mut self,
        path: PathBuf,
        deck: Deck,
        selected: Option<String>,
        cx: &mut Context<Self>,
    ) -> Result<()> {
        self.trusted = trust::is_trusted(&deck)?;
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
        self.events.emit(json!({"event":"deck_opened","trusted":self.trusted,"deck_id":deck.deck_id(),"slides":self.slides.iter().map(|s|&s.id).collect::<Vec<_>>()}));
        if !self.trusted {
            self.status = "View only · This deck can’t run code yet".into();
            self.events
                .emit(json!({"event":"untrusted_notice","deck_id":deck.deck_id()}));
        } else if self.slides.is_empty() {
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
        Ok(())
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
        if !self.trusted || self.slides.is_empty() {
            self.events.emit(json!({"event":"present_refused","reason":"A trusted deck with slides is required"}));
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
