mod app;
mod automation;
mod canvas;
mod deck_view;
mod displays;
mod menu;
mod present;

use anyhow::{Result, bail};
use automation::{Events, Script};
use gpui::{AppContext, QuitMode, WindowOptions};

fn main() -> Result<()> {
    let args: Vec<_> = std::env::args().skip(1).collect();
    let args: Vec<_> = args.iter().map(String::as_str).collect();
    let script = match args.as_slice() {
        ["--version"] => {
            println!("scenima {}", env!("CARGO_PKG_VERSION"));
            return Ok(());
        }
        ["--automation", path] => Some(Script::read(path).unwrap_or_else(|e| automation::fatal(e))),
        [] | ["--list-displays"] => None,
        _ => bail!("Usage: scenima [--version | --list-displays | --automation SCRIPT.json]"),
    };
    let list = args == ["--list-displays"];
    gpui_platform::application()
        .with_quit_mode(QuitMode::LastWindowClosed)
        .run(move |cx| {
            if list {
                displays::list(cx);
                cx.quit();
                return;
            }
            gpui_component::init(cx);
            menu::init(cx);
            let events = Events::new(script.is_some());
            let sink = events.clone();
            let opening = cx.open_window(WindowOptions::default(), move |window, cx| {
                window.set_window_title(scn_core::app_name());
                cx.new(|cx| app::Editor::new(sink, window, cx))
            });
            cx.spawn(async move |cx| {
                let handle = opening.await.unwrap_or_else(|e| automation::fatal(e));
                cx.update(|cx| cx.activate(true));
                if let Some(script) = script {
                    if let Err(e) = script.run(handle, events, cx).await {
                        automation::fatal(e)
                    }
                    cx.update(|cx| cx.quit());
                }
            })
            .detach();
        });
    Ok(())
}
