use anyhow::{Context, Result};
use async_channel::Sender;
use scn_core::{Deck, known};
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

pub fn render(deck: Deck, visible: Visible, tx: &Sender<Result<Update>>) -> Result<()> {
    let home = known::home()?;
    let cache = home.join("cache");
    // Stored renders only save time: if restoring them fails, render as usual.
    if let Err(err) = scn_runtime::render::restore_renders(&deck, &cache) {
        tracing::warn!("could not restore the deck's stored renders: {err}");
    }
    let dir = tempfile::tempdir()?;
    deck.extract(dir.path())?;
    let send = |update| {
        let _ = tx.send_blocking(Ok(update));
    };
    let mut renderer = Renderer::new(&home, cache, Duration::from_secs(300))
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
