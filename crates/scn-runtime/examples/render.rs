use scn_core::Deck;
use scn_runtime::render::{self, Options, Quality, Renderer};
use serde_json::json;
use std::{
    env,
    path::Path,
    time::{Duration, Instant},
};

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let start = Instant::now();
    let mut store = None;
    let mut restore = false;
    let mut args = env::args().skip(1);
    let (mut home, mut cache, mut deck, mut slide, mut visible) = (None, None, None, None, None);
    let mut quality = Quality::Draft;
    while let Some(arg) = args.next() {
        match arg.as_str() {
            "--store" => store = Some(args.next().ok_or("expected OUT.scn")?),
            "--restore" => restore = true,
            "--home" => home = args.next(),
            "--cache" => cache = args.next(),
            "--slide" => slide = Some(args.next().ok_or("expected slide id")?),
            "--visible" => visible = Some(args.next().ok_or("expected ID:STEP")?),
            "--quality" => {
                quality = match args.next().as_deref() {
                    Some("draft") => Quality::Draft,
                    Some("final") => Quality::Final,
                    _ => return Err("expected draft or final".into()),
                }
            }
            path if !path.starts_with('-') && deck.is_none() => deck = Some(arg),
            _ => return Err(format!("unexpected argument {arg}").into()),
        }
    }
    let visible = if let Some(value) = &visible {
        let (id, index) = value.split_once(':').ok_or("expected ID:STEP")?;
        Some((id, index.parse()?))
    } else {
        None
    };
    let options = Options {
        quality,
        slide: slide.as_deref(),
        visible,
    };
    let deck = Deck::open(deck.ok_or("expected DECK.scn")?)?;
    let cache = cache.ok_or("expected --cache")?;
    if let Some(path) = store {
        if restore {
            return Err("choose --store or --restore".into());
        }
        let renders = render::save_with_renders(&deck, Path::new(&cache), Path::new(&path))?;
        println!(
            "{}",
            json!({"path":path, "renders":renders, "ms":start.elapsed().as_millis()})
        );
        return Ok(());
    }
    if restore {
        let copied = render::restore_renders(&deck, Path::new(&cache))?;
        println!(
            "{}",
            json!({"copied":copied, "ms":start.elapsed().as_millis()})
        );
        return Ok(());
    }
    let dir = tempfile::tempdir()?;
    deck.extract(dir.path())?;
    let mut renderer = Renderer::new(
        home.ok_or("expected --home")?,
        cache,
        Duration::from_secs(300),
    );
    let report = renderer.render(&deck, dir.path(), options)?;
    println!("{}", serde_json::to_string(&report)?);
    Ok(())
}
