//! Render a trusted deck, reporting completed jobs in scheduling order.
use crate::{
    Error, Pool,
    cache::{Batch, Key},
    queue::{Job, Queue},
};
use scn_core::{Deck, Slide};
use serde::Serialize;
use serde_json::{Value, json};
use std::{
    fs,
    path::{Path, PathBuf},
    time::{Duration, Instant},
};

#[derive(Clone, Copy, Default)]
pub enum Quality {
    #[default]
    Draft,
    Final,
}

#[derive(Default)]
pub struct Options<'a> {
    pub quality: Quality,
    pub slide: Option<&'a str>,
    pub visible: Option<(&'a str, usize)>,
}

#[derive(Serialize)]
pub struct Report {
    pub slides: Vec<RenderedSlide>,
    pub order: Vec<String>,
    pub ms: u128,
}

#[derive(Serialize)]
pub struct RenderedSlide {
    pub id: String,
    pub steps: Vec<RenderedStep>,
}

#[derive(Serialize)]
pub struct RenderedStep {
    pub name: String,
    pub frame: PathBuf,
    pub clip: PathBuf,
    pub frame_cached: bool,
    pub clip_cached: bool,
}

/// Paths for the completed job are readable, including on cache hits.
pub enum Completed<'a> {
    Frame(&'a RenderedSlide, usize),
    Clips(&'a RenderedSlide),
}

pub struct Renderer<'a> {
    pool: &'a Pool,
    cache: PathBuf,
    timeout: Duration,
}

impl<'a> Renderer<'a> {
    pub fn new(pool: &'a Pool, cache: impl Into<PathBuf>, timeout: Duration) -> Self {
        Self {
            pool,
            cache: cache.into(),
            timeout,
        }
    }

    /// The caller must extract this exact trusted deck to `dir` before rendering.
    pub fn render(&self, deck: &Deck, dir: &Path, options: Options<'_>) -> Result<Report, Error> {
        self.render_with(deck, dir, options, |_| None)
    }

    /// Run on a background thread. After each successful job the callback
    /// can return the latest visible (slide id, step) to promote a pending
    /// frame. Other jobs continue after failures. Returns the first error.
    pub fn render_with(
        &self,
        deck: &Deck,
        dir: &Path,
        options: Options<'_>,
        mut completed: impl FnMut(Completed<'_>) -> Option<(String, usize)>,
    ) -> Result<Report, Error> {
        let start = Instant::now();
        let dir = dir.canonicalize()?;
        let batch = Batch::new(&self.cache)?;
        let quality = match options.quality {
            Quality::Draft => "draft",
            Quality::Final => "final",
        };
        let shared = Key::shared(deck, quality);
        let selected: Vec<_> = deck
            .manifest()
            .slides
            .iter()
            .filter(|s| options.slide.is_none_or(|id| id == s.id))
            .collect();
        if selected.is_empty() {
            return Err(std::io::Error::other("no matching slides").into());
        }
        let mut slides: Vec<_> = selected
            .iter()
            .map(|slide| RenderedSlide {
                id: slide.id.clone(),
                steps: Vec::new(),
            })
            .collect();
        let mut jobs = Queue::new(slides.len());
        let index = |id: &str| selected.iter().position(|s| s.id == id);
        if let Some((id, step)) = options.visible {
            let i =
                index(id).ok_or_else(|| std::io::Error::other(format!("unknown slide {id}")))?;
            jobs.prioritize(i, step);
        }

        let mut order = Vec::new();
        let mut failure = None;
        let mut metadata = vec![None; slides.len()];
        while let Some(job) = jobs.pop() {
            let (i, event, result, label) = match job {
                Job::Load(i, visible) => {
                    let key = shared.slide(deck, selected[i]);
                    let path = batch.output(&key.file("steps", 0, "json"));
                    match self.load(&dir, selected[i], &key, &batch, &path) {
                        Ok(steps) => slides[i].steps = steps,
                        Err(err) => {
                            failure.get_or_insert(err);
                            continue;
                        }
                    }
                    if batch.staged(&path).exists() {
                        metadata[i] = Some(path);
                    }
                    jobs.expand(i, slides[i].steps.len());
                    if let Some(step) = visible
                        && !jobs.prioritize(i, step)
                    {
                        failure.get_or_insert_with(|| {
                            std::io::Error::other(format!(
                                "unknown visible step {}:{step}",
                                slides[i].id
                            ))
                            .into()
                        });
                    }
                    continue;
                }
                Job::Frame(i, step) => {
                    let slide = &slides[i];
                    (
                        i,
                        Completed::Frame(slide, step),
                        self.frame(&batch, &dir, slide, step),
                        format!("frame {} {step}", slide.id),
                    )
                }
                Job::Clips(i) => {
                    let slide = &slides[i];
                    (
                        i,
                        Completed::Clips(slide),
                        self.clips(&batch, &dir, slide, quality),
                        format!("clips {}", slide.id),
                    )
                }
            };
            if let Err(err) = result {
                failure.get_or_insert(err);
                continue;
            }
            // Step discovery alone must never create a cache entry.
            if let Some(path) = metadata[i].take()
                && let Err(err) = batch.publish(&path)
            {
                failure.get_or_insert(err.into());
            }
            order.push(label);
            if let Some((id, step)) = completed(event)
                && let Some(i) = index(&id)
            {
                jobs.prioritize(i, step);
            }
        }
        if let Some(err) = failure {
            return Err(err);
        }
        Ok(Report {
            slides,
            order,
            ms: start.elapsed().as_millis(),
        })
    }

    fn load(
        &self,
        dir: &Path,
        slide: &Slide,
        key: &Key,
        batch: &Batch,
        metadata: &Path,
    ) -> Result<Vec<RenderedStep>, Error> {
        let names = self.names(dir, slide, metadata, batch)?;
        let clips = batch.output(&key.file("clips", 0, "clips"));
        Ok(names
            .into_iter()
            .enumerate()
            .map(|(step, name)| {
                let frame = batch.output(&key.file("frame", step, "png"));
                let clip = clips.join(key.file("clips", step, "mp4"));
                RenderedStep {
                    name,
                    frame_cached: complete(&frame),
                    clip_cached: complete(&clip),
                    frame,
                    clip,
                }
            })
            .collect())
    }

    fn names(
        &self,
        dir: &Path,
        slide: &Slide,
        metadata: &Path,
        batch: &Batch,
    ) -> Result<Vec<String>, Error> {
        match fs::read(metadata) {
            Ok(data) => {
                return serde_json::from_slice(&data).map_err(|e| std::io::Error::other(e).into());
            }
            Err(err) if err.kind() == std::io::ErrorKind::NotFound => {}
            Err(err) => return Err(err.into()),
        }
        // deck.load executes every listed script. Give it a one-slide view
        // without mutating the caller's deck or copying large assets.
        let view = tempfile::tempdir()?;
        for name in ["slides", "lib", "assets", "theme.toml", "editor.json"] {
            std::os::unix::fs::symlink(dir.join(name), view.path().join(name))?;
        }
        fs::write(
            view.path().join("manifest.json"),
            json!({"slides":[slide]}).to_string(),
        )?;
        let reply = self
            .pool
            .call("deck.load", json!({"dir":view.path()}), self.timeout)?;
        let names = step_names(&reply, &slide.id)?;
        fs::write(batch.staged(metadata), json!(names).to_string())?;
        Ok(names)
    }

    fn frame(
        &self,
        batch: &Batch,
        dir: &Path,
        slide: &RenderedSlide,
        step: usize,
    ) -> Result<(), Error> {
        let target = &slide.steps[step];
        if target.frame_cached {
            return Ok(());
        }
        let out = batch.staged(&target.frame);
        let reply = self.pool.call(
            "render_frame",
            json!({"dir":dir, "slide":slide.id, "step":step, "out":out}),
            self.timeout,
        )?;
        if reply["png"] != json!(out) || !complete(&out) {
            return Err(Error::Protocol("missing rendered frame".into()));
        }
        batch.publish(&target.frame)?;
        Ok(())
    }

    fn clips(
        &self,
        batch: &Batch,
        dir: &Path,
        slide: &RenderedSlide,
        quality: &str,
    ) -> Result<(), Error> {
        if slide.steps.iter().all(|s| s.clip_cached) {
            return Ok(());
        }
        // One worker request produces the entire set. Validate it in private
        // and publish the directory with one rename.
        let target = slide.steps[0].clip.parent().unwrap();
        let out = batch.staged(target);
        let reply = self.pool.call(
            "render_clips",
            json!({"dir":dir, "slide":slide.id, "quality":quality, "out_dir":out}),
            self.timeout,
        )?;
        stage_clips(slide, &out, &reply)?;
        if let Err(err) = batch.publish(target) {
            // A concurrent render may have won, or an existing set may
            // have lost a file. Repair only missing entries after validation.
            if !target.is_dir() {
                return Err(err.into());
            }
            for step in &slide.steps {
                if !complete(&step.clip) {
                    fs::rename(out.join(step.clip.file_name().unwrap()), &step.clip)?;
                }
            }
        }
        Ok(())
    }
}

fn complete(path: &Path) -> bool {
    path.symlink_metadata()
        .is_ok_and(|m| m.is_file() && m.len() > 0)
}

fn step_names(description: &Value, id: &str) -> Result<Vec<String>, Error> {
    let steps = description["slides"]
        .as_array()
        .and_then(|slides| slides.iter().find(|s| s["id"] == id))
        .and_then(|slide| slide["steps"].as_array())
        .filter(|steps| !steps.is_empty())
        .ok_or_else(|| Error::Protocol(format!("missing steps for {id}")))?;
    steps
        .iter()
        .map(|step| {
            step["name"]
                .as_str()
                .map(str::to_owned)
                .ok_or_else(|| Error::Protocol(format!("missing step name for {id}")))
        })
        .collect()
}

fn stage_clips(slide: &RenderedSlide, out: &Path, reply: &Value) -> Result<(), Error> {
    let clips = reply["clips"]
        .as_array()
        .filter(|clips| clips.len() == slide.steps.len())
        .ok_or_else(|| Error::Protocol(format!("wrong clip count for {}", slide.id)))?;
    for (i, (clip, step)) in clips.iter().zip(&slide.steps).enumerate() {
        let source = out.join(format!("{i}.mp4"));
        if clip["step"] != step.name || clip["file"] != json!(source) || !complete(&source) {
            return Err(Error::Protocol(format!(
                "invalid clip for {} step {i}",
                slide.id
            )));
        }
        fs::rename(source, out.join(step.clip.file_name().unwrap()))?;
    }
    Ok(())
}
