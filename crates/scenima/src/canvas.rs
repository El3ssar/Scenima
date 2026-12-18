use anyhow::{Context, Result, ensure};
use async_channel::Sender;
use scn_core::{Deck, trust};
use scn_media::{Step, StepPlayer};
use scn_runtime::render::{Completed, Description, Options, Quality, Renderer, Report};
use std::{
    path::PathBuf,
    sync::{Arc, Mutex},
    time::Duration,
};

pub type Selection = (String, usize);
pub type Visible = Arc<Mutex<Selection>>;

pub enum Update {
    Installing,
    Started(u64),
    Loaded(usize, Description),
    Frame(Selection, PathBuf),
    Ready(Report),
}

pub fn player(report: &Report) -> Result<StepPlayer> {
    StepPlayer::with_openings(report.descriptions.iter().zip(&report.slides).map(
        |(slide, rendered)| {
            let steps = slide.steps.iter().map(|step| Step {
                autoplay: step.autoplay,
                animated: step.animated,
            });
            (steps, rendered.back_to_opening)
        },
    ))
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
    let send = |update| {
        let _ = tx.send_blocking(Ok(update));
    };
    let mut renderer = Renderer::new(&home, home.join("cache"), Duration::from_secs(300))
        .on_installing(|| send(Update::Installing))
        .on_started(|pid| send(Update::Started(pid)));
    let mut last_visible = visible.lock().unwrap().clone();
    let (id, step) = last_visible.clone();
    let options = Options {
        quality: Quality::Final,
        visible: Some((&id, step)),
        slide: None,
    };
    let report = renderer.render_with(&deck, dir.path(), options, |job| {
        match job {
            Completed::Loaded(index, slide) => {
                send(Update::Loaded(index, slide.clone()));
            }
            Completed::Frame(slide, i) => {
                send(Update::Frame(
                    (slide.id.clone(), i),
                    slide.steps[i].frame.clone(),
                ));
            }
            Completed::Clips(_) => {}
        }
        let current = visible.lock().unwrap();
        (*current != last_visible).then(|| {
            last_visible.clone_from(&current);
            last_visible.clone()
        })
    })?;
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
