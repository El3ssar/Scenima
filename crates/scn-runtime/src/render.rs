//! Render a trusted deck, reporting completed jobs in scheduling order.
use crate::{
    Error, Pool,
    cache::{Batch, Key},
    queue::{Job, Queue},
};
use scn_core::{Deck, Slide};
use serde::{Deserialize, Serialize};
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
    #[serde(skip)]
    pub descriptions: Vec<Description>,
    pub order: Vec<String>,
    pub ms: u128,
}

/// Public playback data from deck.load, excluding speaker notes.
#[derive(Clone, Default, Deserialize, Serialize)]
pub struct Description {
    pub id: String,
    pub title: String,
    pub steps: Vec<StepDescription>,
}

#[derive(Clone, Deserialize, Serialize)]
pub struct StepDescription {
    pub name: String,
    pub autoplay: bool,
    pub animated: bool,
    pub seconds: f64,
    pub r#loop: bool,
    pub transition: Option<String>,
    pub transition_seconds: f64,
}

#[derive(Serialize)]
pub struct RenderedSlide {
    pub back_to_opening: bool,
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

/// Descriptions arrive before rendering. Frame and clip events carry
/// readable paths, including on cache hits.
pub enum Completed<'a> {
    Loaded(usize, &'a Description),
    Frame(&'a RenderedSlide, usize),
    Clips(&'a RenderedSlide),
}

enum PoolState {
    Pending,
    Ready(Pool),
    Failed(String),
}

pub struct Renderer<'a> {
    home: PathBuf,
    pool: PoolState,
    installing: Option<Box<dyn Fn() + 'a>>,
    started: Option<Box<dyn Fn(u64) + 'a>>,
    cache: PathBuf,
    timeout: Duration,
}

impl<'a> Renderer<'a> {
    pub fn new(home: impl Into<PathBuf>, cache: impl Into<PathBuf>, timeout: Duration) -> Self {
        Self {
            home: home.into(),
            pool: PoolState::Pending,
            installing: None,
            started: None,
            cache: cache.into(),
            timeout,
        }
    }

    /// Called before checking or installing the runtime on the first cache miss.
    pub fn on_installing(mut self, installing: impl Fn() + 'a) -> Self {
        self.installing = Some(Box::new(installing));
        self
    }

    pub fn on_started(mut self, started: impl Fn(u64) + 'a) -> Self {
        self.started = Some(Box::new(started));
        self
    }

    fn start_pool(&self) -> Result<Pool, Error> {
        if let Some(installing) = &self.installing {
            installing();
        }
        let pool = Pool::new(crate::install(&self.home)?, 1)?;
        // Pool::new is lazy. Include worker startup in the setup attempt.
        let ping = pool.call("ping", json!({}), self.timeout)?;
        let pid = ping["pid"]
            .as_u64()
            .ok_or_else(|| Error::Protocol("missing worker PID".into()))?;
        if let Some(started) = &self.started {
            started(pid);
        }
        Ok(pool)
    }

    fn call(&mut self, method: &str, params: Value) -> Result<Value, Error> {
        match &self.pool {
            PoolState::Ready(pool) => return pool.call(method, params, self.timeout),
            PoolState::Failed(message) => return Err(std::io::Error::other(message.clone()).into()),
            PoolState::Pending => {}
        }
        let pool = self.start_pool().inspect_err(|err| {
            self.pool = PoolState::Failed(err.to_string());
        })?;
        let result = pool.call(method, params, self.timeout);
        self.pool = PoolState::Ready(pool);
        result
    }

    /// The caller must extract this exact trusted deck to `dir` before rendering.
    pub fn render(
        &mut self,
        deck: &Deck,
        dir: &Path,
        options: Options<'_>,
    ) -> Result<Report, Error> {
        self.render_with(deck, dir, options, |_| None)
    }

    /// Run on a background thread. After each successful job the callback
    /// can return the latest visible (slide id, step) to promote a pending
    /// frame. Other jobs continue after failures. Returns the first error.
    pub fn render_with(
        &mut self,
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
                back_to_opening: false,
                steps: Vec::new(),
            })
            .collect();
        let mut descriptions = vec![Description::default(); slides.len()];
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
                    match self.description(&dir, selected[i], &path, &batch) {
                        Ok(description) => descriptions[i] = description,
                        Err(err) => {
                            failure.get_or_insert(err);
                            continue;
                        }
                    }
                    if batch.staged(&path).exists() {
                        metadata[i] = Some(path);
                    }
                    slides[i].steps = render_paths(&descriptions[i], &key, &batch);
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
                    if let Some((id, step)) = completed(Completed::Loaded(i, &descriptions[i]))
                        && let Some(next) = index(&id)
                    {
                        jobs.prioritize(next, step);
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
        if options.slide.is_none() {
            set_openings(&mut slides)?;
        }
        Ok(Report {
            slides,
            descriptions,
            order,
            ms: start.elapsed().as_millis(),
        })
    }

    fn description(
        &mut self,
        dir: &Path,
        slide: &Slide,
        metadata: &Path,
        batch: &Batch,
    ) -> Result<Description, Error> {
        match fs::read(metadata) {
            Ok(data) => {
                // Older caches contain only a list of step names.
                if let Ok(description) = serde_json::from_slice::<Description>(&data)
                    && description.id == slide.id
                    && !description.steps.is_empty()
                {
                    return Ok(description);
                }
                tracing::debug!(slide = %slide.id, "ignoring invalid or outdated cached steps");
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
        let reply = self.call("deck.load", json!({"dir":view.path()}))?;
        let description: Description = serde_json::from_value(reply["slides"][0].clone())
            .map_err(|e| Error::Protocol(e.to_string()))?;
        if description.id != slide.id || description.steps.is_empty() {
            return Err(Error::Protocol(format!("missing steps for {}", slide.id)));
        }
        fs::write(batch.staged(metadata), json!(description).to_string())?;
        Ok(description)
    }

    fn frame(
        &mut self,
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
        let reply = self.call(
            "render_frame",
            json!({"dir":dir, "slide":slide.id, "step":step, "out":out}),
        )?;
        if reply["png"] != json!(out) || !complete(&out) {
            return Err(Error::Protocol("missing rendered frame".into()));
        }
        batch.publish(&target.frame)?;
        Ok(())
    }

    fn clips(
        &mut self,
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
        let reply = self.call(
            "render_clips",
            json!({"dir":dir, "slide":slide.id, "quality":quality, "out_dir":out}),
        )?;
        stage_clips(slide, &out, &reply)?;
        if let Err(err) = batch.publish(target) {
            // A concurrent render may have won, or an existing set may
            // have lost a file. Repair only missing entries after validation.
            if !target.is_dir() {
                return Err(err.into());
            }
            let names = slide
                .steps
                .iter()
                .map(|step| step.clip.file_name().unwrap());
            for name in names.chain([OPENING, SAME_START].map(std::ffi::OsStr::new)) {
                let dest = target.join(name);
                if !complete(&dest) {
                    fs::rename(out.join(name), dest)?;
                }
            }
        }
        Ok(())
    }
}

const OPENING: &str = "opening.png";
const SAME_START: &str = "same_start.json";

// Only the comparison with the start travels with a slide. Its predecessor
// depends on the current manifest, even on a completely cached render.
fn set_openings(slides: &mut [RenderedSlide]) -> Result<(), Error> {
    let mut previous = None;
    for slide in slides {
        let clips = slide.steps[0].clip.parent().unwrap();
        let same_start: bool = serde_json::from_slice(&fs::read(clips.join(SAME_START))?)
            .map_err(|e| Error::Protocol(e.to_string()))?;
        slide.back_to_opening = !same_start
            && match previous {
                None => true,
                Some(last) => !same_picture(&clips.join(OPENING), last)?,
            };
        previous = Some(slide.steps.last().unwrap().frame.as_path());
    }
    Ok(())
}

fn same_picture(a: &Path, b: &Path) -> Result<bool, Error> {
    fn read(path: &Path) -> Result<image::RgbImage, Error> {
        let image = image::open(path).map_err(std::io::Error::other)?;
        if (image.width(), image.height()) != (1920, 1080) {
            return Err(Error::Protocol(format!(
                "wrong frame size: {}",
                path.display()
            )));
        }
        Ok(image.into_rgb8())
    }
    let a = read(a)?;
    let b = read(b)?;
    Ok(same_tiles(a.as_raw(), b.as_raw()))
}

fn same_tiles(a: &[u8], b: &[u8]) -> bool {
    const ROW: usize = 1920 * 3;
    const TILE: usize = 80;
    // Accumulate RGB differences separately for each tile in a horizontal
    // band. The last band has only 40 rows.
    for (a, b) in a.chunks(ROW * TILE).zip(b.chunks(ROW * TILE)) {
        let mut sums = [0u32; 1920 / TILE];
        let limit = (2 * a.len() / sums.len()) as u32;
        let (a, _) = a.as_chunks::<{ TILE * 3 }>();
        let (b, _) = b.as_chunks::<{ TILE * 3 }>();
        for (i, (a, b)) in a.iter().zip(b).enumerate() {
            if a != b {
                let sum = &mut sums[i % (1920 / TILE)];
                *sum += a
                    .iter()
                    .zip(b)
                    .map(|(x, y)| u32::from(x.abs_diff(*y)))
                    .sum::<u32>();
                if *sum > limit {
                    return false;
                }
            }
        }
    }
    true
}

fn complete(path: &Path) -> bool {
    path.symlink_metadata()
        .is_ok_and(|m| m.is_file() && m.len() > 0)
}

fn render_paths(description: &Description, key: &Key, batch: &Batch) -> Vec<RenderedStep> {
    let clips = batch.output(&key.file("clips", 0, "clips"));
    let has_opening = complete(&clips.join(OPENING)) && complete(&clips.join(SAME_START));
    description
        .steps
        .iter()
        .enumerate()
        .map(|(step, info)| {
            let frame = batch.output(&key.file("frame", step, "png"));
            let clip = clips.join(key.file("clips", step, "mp4"));
            RenderedStep {
                name: info.name.clone(),
                frame_cached: complete(&frame),
                clip_cached: has_opening && complete(&clip),
                frame,
                clip,
            }
        })
        .collect()
}

fn stage_clips(slide: &RenderedSlide, out: &Path, reply: &Value) -> Result<(), Error> {
    let opening = out.join(OPENING);
    if reply["opening"] != json!(opening) || !complete(&opening) {
        return Err(Error::Protocol(format!("missing opening for {}", slide.id)));
    }
    let same = same_picture(&opening, &slide.steps[0].frame)?;
    fs::write(out.join(SAME_START), same.to_string())?;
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

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn threshold_is_strict_and_counts_only_actual_rows_in_the_bottom_tile() {
        let a = vec![0; 1920 * 1080 * 3];
        let mut b = a.clone();
        let (rows, _) = b.as_chunks_mut::<{ 1920 * 3 }>();
        for row in &mut rows[1040..] {
            row[80 * 3..160 * 3].fill(2);
        }
        assert!(same_tiles(&a, &b));
        b[(1040 * 1920 + 80) * 3] += 1;
        assert!(!same_tiles(&a, &b));
    }

    fn cached_slide(root: &Path, id: &str, opening: u8, held: u8) -> RenderedSlide {
        let dir = root.join(id);
        fs::create_dir(&dir).unwrap();
        let frame = dir.join("start.png");
        let picture = |value| image::RgbImage::from_pixel(1920, 1080, image::Rgb([value; 3]));
        picture(held).save(&frame).unwrap();
        picture(opening).save(dir.join(OPENING)).unwrap();
        let slide = RenderedSlide {
            id: id.into(),
            back_to_opening: false,
            steps: vec![RenderedStep {
                name: "start".into(),
                frame,
                clip: dir.join("start.mp4"),
                frame_cached: true,
                clip_cached: true,
            }],
        };
        let source = dir.join("0.mp4");
        fs::write(&source, b"clip").unwrap();
        stage_clips(
            &slide,
            &dir,
            &json!({
                "opening": dir.join(OPENING),
                "clips": [{"step": "start", "file": source}]
            }),
        )
        .unwrap();
        slide
    }

    #[test]
    fn edited_predecessor_changes_back_without_rebuilding_the_next_slide() {
        let dir = tempfile::tempdir().unwrap();
        let mut slides = [
            cached_slide(dir.path(), "previous", 0, 0),
            cached_slide(dir.path(), "next", 0, 255),
        ];
        set_openings(&mut slides).unwrap();
        assert!(!slides[0].back_to_opening);
        assert!(!slides[1].back_to_opening);
        slides[0] = cached_slide(dir.path(), "edited", 0, 100);
        set_openings(&mut slides).unwrap();
        assert!(slides[0].back_to_opening);
        assert!(slides[1].back_to_opening);

        // A later step, not the start, now ends on the next opening.
        let mut last = cached_slide(dir.path(), "last", 100, 0);
        slides[0].steps.append(&mut last.steps);
        set_openings(&mut slides).unwrap();
        assert!(!slides[1].back_to_opening);
    }

    #[test]
    fn reordered_cached_slides_use_the_new_predecessor() {
        let dir = tempfile::tempdir().unwrap();
        let mut slides = [
            cached_slide(dir.path(), "a", 0, 0),
            cached_slide(dir.path(), "b", 255, 255),
            cached_slide(dir.path(), "c", 0, 255),
        ];
        set_openings(&mut slides).unwrap();
        assert!(slides[2].back_to_opening);
        slides.swap(0, 1);
        set_openings(&mut slides).unwrap();
        assert!(!slides[2].back_to_opening);
    }

    #[test]
    fn failed_setup_is_attempted_only_once() {
        let home = tempfile::NamedTempFile::new().unwrap();
        let cache = tempfile::tempdir().unwrap();
        let attempts = std::cell::Cell::new(0);
        let mut renderer = Renderer::new(home.path(), cache.path(), Duration::ZERO)
            .on_installing(|| attempts.set(attempts.get() + 1));
        for method in ["deck.load", "render_frame", "render_clips"] {
            assert!(matches!(
                renderer.call(method, json!({})),
                Err(Error::Io(_))
            ));
        }
        assert_eq!(attempts.get(), 1);
    }

    #[test]
    fn cached_final_deck_needs_no_runtime_and_serves_visible_slide_first() {
        let home = tempfile::tempdir().unwrap();
        let cache = home.path().join("cache");
        fs::create_dir(&cache).unwrap();
        let mut deck = Deck::create("Cached");
        for id in ["first", "second"] {
            let path = home.path().join(format!("{id}.py"));
            fs::write(&path, "class Example(Slide): pass\n").unwrap();
            deck.import_slide(path).unwrap();
        }
        let dir = tempfile::tempdir().unwrap();
        deck.extract(dir.path()).unwrap();
        let shared = Key::shared(&deck, "final");
        let steps = json!([{
            "name":"start", "seconds":1.5, "autoplay":true, "animated":true,
            "loop":false, "transition":"dissolve", "transition_seconds":0.6
        }]);
        for slide in &deck.manifest().slides {
            let key = shared.slide(&deck, slide);
            let description = json!({"id":slide.id, "title":"Title", "steps":steps});
            fs::write(
                cache.join(key.file("steps", 0, "json")),
                description.to_string(),
            )
            .unwrap();
            fs::write(cache.join(key.file("frame", 0, "png")), b"frame").unwrap();
            let clips = cache.join(key.file("clips", 0, "clips"));
            fs::create_dir(&clips).unwrap();
            fs::write(clips.join(key.file("clips", 0, "mp4")), b"clip").unwrap();
            fs::write(clips.join(OPENING), b"opening").unwrap();
            fs::write(clips.join(SAME_START), "true").unwrap();
        }
        let options = Options {
            quality: Quality::Final,
            visible: Some(("second", 0)),
            slide: None,
        };
        let report = Renderer::new(home.path(), cache, Duration::ZERO)
            .on_installing(|| panic!("unexpected runtime setup"))
            .on_started(|_| panic!("unexpected worker"))
            .render(&deck, dir.path(), options)
            .unwrap();
        assert!(!home.path().join("runtime").exists());
        assert_eq!(report.order[0], "frame second 0");
        assert_eq!(report.descriptions[0].id, "first");
        assert_eq!(report.descriptions[1].title, "Title");
        assert_eq!(json!(report.descriptions[1].steps), steps);
    }
}
