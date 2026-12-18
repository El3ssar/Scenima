use scn_core::Deck;
use scn_runtime::{
    Pool, install,
    render::{Options, Quality, Renderer},
};
use std::{env, time::Duration};

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mut args = env::args().skip(1);
    let (mut home, mut cache, mut deck, mut slide, mut visible) = (None, None, None, None, None);
    let mut quality = Quality::Draft;
    while let Some(arg) = args.next() {
        match arg.as_str() {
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
    let dir = tempfile::tempdir()?;
    deck.extract(dir.path())?;
    let pool = Pool::new(install(home.ok_or("expected --home")?)?, 1)?;
    let renderer = Renderer::new(
        &pool,
        cache.ok_or("expected --cache")?,
        Duration::from_secs(300),
    );
    let report = renderer.render(&deck, dir.path(), options)?;
    println!("{}", serde_json::to_string(&report)?);
    Ok(())
}
