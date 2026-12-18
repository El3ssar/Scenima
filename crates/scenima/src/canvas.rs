use anyhow::{Context, Result, ensure};
use async_channel::Sender;
use scn_core::{Deck, trust};
use scn_media::{Step, StepPlayer};
use scn_runtime::{
    Pool, install,
    render::{Completed, Options, Quality, Renderer, Report},
};
use serde::Deserialize;
use serde_json::json;
use std::{
    path::PathBuf,
    sync::{Arc, Mutex},
    time::Duration,
};

pub type Selection = (String, usize);
pub type Visible = Arc<Mutex<Selection>>;

#[derive(Deserialize)]
pub struct Slide {
    pub id: String,
    pub steps: Vec<Metadata>,
}
#[derive(Deserialize)]
pub struct Metadata {
    pub name: String,
    autoplay: bool,
    animated: bool,
}

pub enum Update {
    Started(u64),
    Loaded(Vec<Slide>),
    Frame(Selection, PathBuf),
    Ready(Report),
}

pub fn player(slides: &[Slide], report: &Report) -> Result<StepPlayer> {
    ensure!(slides.len() == report.slides.len(), "slide count changed");
    for (slide, rendered) in slides.iter().zip(&report.slides) {
        ensure!(
            slide.id == rendered.id
                && slide
                    .steps
                    .iter()
                    .map(|s| &s.name)
                    .eq(rendered.steps.iter().map(|s| &s.name)),
            "step list changed during rendering"
        );
    }
    StepPlayer::new(slides.iter().map(|s| {
        s.steps.iter().map(|m| Step {
            autoplay: m.autoplay,
            animated: m.animated,
        })
    }))
    .context("no steps")
}

// Only extract and render the snapshot whose executable hash we checked.
// A later replacement of the archive on disk cannot change the worker input.
pub fn render(deck: Deck, visible: Visible, tx: &Sender<Result<Update>>) -> Result<()> {
    render_in(trust::home()?, deck, visible, tx)
}

fn render_in(
    home: PathBuf,
    deck: Deck,
    visible: Visible,
    tx: &Sender<Result<Update>>,
) -> Result<()> {
    ensure!(trust::is_trusted_in(&home, &deck)?, "deck is view-only");
    let dir = tempfile::tempdir()?;
    deck.extract(dir.path())?;
    let pool = Pool::new(install(&home)?, 1)?;
    let timeout = Duration::from_secs(300);
    let ping = pool.call("ping", json!({}), timeout)?;
    let send = |update| tx.send_blocking(Ok(update)).is_ok();
    if !send(Update::Started(
        ping["pid"].as_u64().context("missing worker PID")?,
    )) {
        return Ok(());
    }
    let mut loaded = pool.call("deck.load", json!({"dir":dir.path()}), timeout)?;
    if !send(Update::Loaded(serde_json::from_value(
        loaded["slides"].take(),
    )?)) {
        return Ok(());
    }
    let (id, step) = visible.lock().unwrap().clone();
    let options = Options {
        quality: Quality::Final,
        visible: Some((&id, step)),
        slide: None,
    };
    let report = Renderer::new(&pool, home.join("cache"), timeout).render_with(
        &deck,
        dir.path(),
        options,
        |job| {
            if let Completed::Frame(slide, i) = job {
                send(Update::Frame(
                    (slide.id.clone(), i),
                    slide.steps[i].frame.clone(),
                ));
            }
            Some(visible.lock().unwrap().clone())
        },
    )?;
    send(Update::Ready(report));
    Ok(())
}

#[test]
fn changed_code_stops_before_runtime_setup() -> Result<()> {
    let home = tempfile::tempdir()?;
    let mut deck = Deck::create("Original");
    trust::record_in(home.path(), &deck)?;
    deck.set_lib("changed.py", b"VALUE = 1".to_vec())?;
    let (tx, rx) = async_channel::unbounded();
    let result = render_in(home.path().to_owned(), deck, Visible::default(), &tx);
    assert_eq!(result.unwrap_err().to_string(), "deck is view-only");
    assert!(rx.is_empty());
    assert!(!home.path().join("runtime").exists());
    assert!(!home.path().join("cache").exists());
    Ok(())
}
