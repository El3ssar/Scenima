mod app;
mod automation;
mod canvas;
mod cli;
mod deck_view;
mod displays;
mod menu;
mod present;

use anyhow::Result;
use automation::{Events, Script};
use gpui::{AppContext, QuitMode, WindowOptions};

fn main() -> Result<()> {
    let args = cli::parse();
    if let Some(("export", export)) = args.subcommand() {
        return cli::export(export);
    }
    let script = args
        .get_one::<String>("automation")
        .map(|path| Script::read(path).unwrap_or_else(|e| automation::fatal(e)));
    let list = args.get_flag("list-displays");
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
                let editor = cx.new(|cx| app::Editor::new(sink, window, cx));
                let weak = editor.downgrade();
                cx.on_action(move |_: &menu::Save, cx| {
                    let _ = weak.update(cx, |editor, cx| {
                        if let Err(error) = editor.save() {
                            editor.fail(error, cx);
                        }
                    });
                });
                editor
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
