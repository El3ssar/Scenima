use std::time::Duration;

use gpui::{App, AppContext, DisplayId, QuitMode, Window, WindowOptions};
use gpui_component::Root;
use serde_json::{Value, json};
use spike_editor::SlideEditor;

const SAMPLE: &str = include_str!("../../../tests/risk-spikes/fixtures/worker_slide.py");

fn list_displays(cx: &App) {
    let primary = cx.primary_display().map(|display| display.id());
    let displays: Vec<_> = cx
        .displays()
        .into_iter()
        .map(|display| {
            let size = display.bounds().size;
            json!({
                "id": u64::from(display.id()),
                "width": size.width.as_f32(),
                "height": size.height.as_f32(),
                "primary": Some(display.id()) == primary,
            })
        })
        .collect();
    println!("{}", Value::Array(displays));
}

fn report(window: &Window, cx: &App, target: DisplayId) -> Option<Value> {
    let display = window.display(cx)?;
    let size = window.bounds().size;
    let fullscreen = window.is_simple_fullscreen() || window.is_fullscreen();
    if !fullscreen || display.id() != target || size != display.bounds().size {
        return None;
    }
    Some(json!({
        "display": u64::from(display.id()),
        "fullscreen": fullscreen,
        "width": size.width.as_f32(),
        "height": size.height.as_f32(),
    }))
}

fn open_editor(cx: &mut App, display_id: Option<DisplayId>, print_report: bool) {
    if let Some(id) = display_id
        && cx.find_display(id).is_none()
    {
        eprintln!("Unknown display {id:?}");
        std::process::exit(2);
    }
    gpui_component::init(cx);
    let options = WindowOptions {
        display_id,
        ..Default::default()
    };
    let opening = cx.open_window(options, |window, cx| {
        window.set_window_title("Scenima · worker_slide.py");
        let view = cx.new(|cx| SlideEditor::new(SAMPLE, window, cx));
        let state = view.read(cx).0.clone();
        let root = cx.new(|cx| Root::new(view, window, cx));
        state.update(cx, |state, cx| state.focus(window, cx));
        root
    });
    cx.spawn(async move |cx| {
        let handle = opening.await.expect("could not open slide editor");
        cx.update(|cx| cx.activate(true));
        let Some(target) = display_id else { return };
        handle
            .update(cx, |_, window, _| {
                // Cover the whole panel on Macs with a camera housing.
                #[cfg(target_os = "macos")]
                window.toggle_simple_fullscreen();
                #[cfg(not(target_os = "macos"))]
                window.toggle_fullscreen();
            })
            .expect("editor closed before entering full screen");
        if !print_report {
            return;
        }
        for _ in 0..400 {
            cx.background_executor()
                .timer(Duration::from_millis(50))
                .await;
            let result = handle
                .update(cx, |_, window, cx| report(window, cx, target))
                .expect("editor closed before reporting");
            if let Some(result) = result {
                println!("{result}");
                cx.update(|cx| cx.quit());
                return;
            }
        }
        eprintln!("Timed out waiting for full screen on {target:?}");
        std::process::exit(1);
    })
    .detach();
}

fn main() {
    let args: Vec<_> = std::env::args().skip(1).collect();
    gpui_platform::application()
        .with_quit_mode(QuitMode::LastWindowClosed)
        .run(move |cx| {
            let args: Vec<_> = args.iter().map(String::as_str).collect();
            match args.as_slice() {
                [] => open_editor(cx, None, false),
                ["--list-displays"] => {
                    list_displays(cx);
                    cx.quit();
                }
                ["--fullscreen", "--display", id] | ["--fullscreen", "--display", id, "--report"]
                    if let Ok(id) = id.parse::<u64>() => {
                        open_editor(cx, Some(id.into()), args.len() == 4);
                    }
                _ => {
                    eprintln!("Usage: spike-editor [--list-displays | --fullscreen --display ID [--report]]");
                    std::process::exit(2);
                }
            }
        });
}
