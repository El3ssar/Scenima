//! Exercise presentation without a clock or window. Only run with trusted decks.
use anyhow::{Context, Result, bail, ensure};
use scn_core::Deck;
use scn_media::{Phase, Step, StepPlayer};
use scn_runtime::{
    Pool, install,
    render::{Options, Quality, Renderer},
};
use serde::Deserialize;
use serde_json::json;
use std::{
    collections::HashSet,
    fs,
    path::{Path, PathBuf},
    time::Duration,
};

#[derive(Deserialize)]
struct Slide {
    id: String,
    steps: Vec<Metadata>,
}

#[derive(Deserialize)]
struct Metadata {
    name: String,
    autoplay: bool,
    animated: bool,
}

fn dump_frame(backend: &str, clip: &Path, held: bool, path: &Path) -> Result<()> {
    let mut decoder = scn_media::open(backend, clip)?;
    let mut frame = if held {
        decoder.seek_last()?
    } else {
        decoder.next_frame()?.context("empty clip")?
    };
    for pixel in frame.bgra.as_chunks_mut::<4>().0 {
        pixel.swap(0, 2);
    }
    image::save_buffer(
        path,
        &frame.bgra,
        frame.width,
        frame.height,
        image::ColorType::Rgba8,
    )?;
    Ok(())
}

fn main() -> Result<()> {
    let mut args = pico_args::Arguments::from_env();
    let home: PathBuf = args.value_from_str("--home")?;
    let cache: PathBuf = args.value_from_str("--cache")?;
    let keys: String = args.value_from_str("--keys")?;
    let dump: PathBuf = args.value_from_str("--dump")?;
    let backend: Option<String> = args.opt_value_from_str("--backend")?;
    let backend = backend.as_deref().unwrap_or(if cfg!(target_os = "macos") {
        "avf"
    } else {
        "ffmpeg"
    });
    let path: PathBuf = args.free_from_str()?;
    ensure!(args.finish().is_empty(), "unexpected arguments");

    let deck = Deck::open(path)?;
    let dir = tempfile::tempdir()?;
    deck.extract(dir.path())?;
    let pool = Pool::new(install(home)?, 1)?;
    let timeout = Duration::from_secs(300);
    let mut loaded = pool.call("deck.load", json!({"dir": dir.path()}), timeout)?;
    let slides: Vec<Slide> = serde_json::from_value(loaded["slides"].take())?;
    let mut player = StepPlayer::new(slides.iter().map(|slide| {
        slide.steps.iter().map(|step| Step {
            autoplay: step.autoplay,
            animated: step.animated,
        })
    }))
    .context("deck has no steps")?;
    let report = Renderer::new(&pool, cache, timeout).render(
        &deck,
        dir.path(),
        Options {
            quality: Quality::Final,
            ..Options::default()
        },
    )?;

    fs::create_dir_all(&dump)?;
    let mut events = Vec::new();
    let mut written = HashSet::new();
    let mut record = |key: &str, player: &StepPlayer| -> Result<()> {
        let (s, k, phase) = player.state();
        let slide = &slides[s];
        let step = &slide.steps[k];
        let clip = report
            .slides
            .get(s)
            .filter(|rendered| rendered.id == slide.id)
            .and_then(|rendered| rendered.steps.get(k))
            .filter(|rendered| rendered.name == step.name)
            .with_context(|| format!("missing clip for {}.{}", slide.id, step.name))?;
        let state = match phase {
            Phase::First => "first",
            Phase::Playing => "playing",
            Phase::Held => "held",
        };
        // No time passes between keys. Playing begins on the first frame.
        let held = phase == Phase::Held;
        let which = if held { "last" } else { "first" };
        let frame = format!("{s}-{k}-{which}.png");
        if written.insert((s, k, held)) {
            dump_frame(backend, &clip.clip, held, &dump.join(&frame))
                .with_context(|| format!("decoding {}", clip.clip.display()))?;
        }
        events.push(json!({
            "key": key,
            "slide": slide.id,
            "step": step.name,
            "state": state,
            "frame": frame,
        }));
        Ok(())
    };

    record("open", &player)?;
    for key in keys.split_terminator(',') {
        match key {
            "next" => player.advance(),
            "back" => player.back(),
            "wait" => player.clip_ended(),
            _ => bail!("unknown key {key}"),
        }
        record(key, &player)?;
    }
    println!("{}", json!({"events": events}));
    Ok(())
}
