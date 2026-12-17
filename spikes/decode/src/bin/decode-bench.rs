use anyhow::{Context, Result, ensure};
use serde_json::json;
use std::{path::PathBuf, time::Instant};

fn main() -> Result<()> {
    let mut args = pico_args::Arguments::from_env();
    let backend: String = args.value_from_str("--backend")?;
    let index: Option<usize> = args.opt_value_from_str("--frame")?;
    let dump: Option<PathBuf> = args.opt_value_from_str("--dump")?;
    let file: PathBuf = args.free_from_str()?;
    ensure!(
        args.finish().is_empty() && index.is_some() == dump.is_some(),
        "expected --backend NAME [--frame N --dump PATH] FILE"
    );
    let mut decoder = spike_decode::open(&backend, &file)?;
    let mut times = Vec::new();
    let mut selected = None;
    let mut size = None;
    let start = Instant::now();
    loop {
        let before = Instant::now();
        let Some(frame) = decoder.next_frame()? else {
            break;
        };
        let ms = before.elapsed().as_secs_f64() * 1000.;
        size.get_or_insert((frame.width, frame.height));
        if index == Some(times.len()) {
            selected = Some(frame.bgra);
        }
        times.push(ms);
    }
    let seconds = start.elapsed().as_secs_f64();
    let (width, height) = size.context("empty video")?;
    if let Some(path) = dump {
        std::fs::write(path, selected.context("frame out of range")?)?;
    }
    times.sort_unstable_by(f64::total_cmp);
    let frames = times.len();
    let percentile = |p: usize| times[(frames * p).div_ceil(100) - 1];
    println!(
        "{}",
        json!({"backend": backend,"frames":frames,"width":width,"height":height,
        "seconds":seconds,"fps":frames as f64/seconds,"p50_ms":percentile(50),"p99_ms":percentile(99)})
    );
    Ok(())
}
