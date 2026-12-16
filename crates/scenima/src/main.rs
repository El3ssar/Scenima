use gpui::{AppContext, Empty, QuitMode, WindowOptions};

fn main() {
    if std::env::args_os().skip(1).any(|arg| arg == "--version") {
        println!("scenima {}", env!("CARGO_PKG_VERSION"));
        return;
    }

    gpui_platform::application()
        .with_quit_mode(QuitMode::LastWindowClosed)
        .run(|cx| {
            let opening = cx.open_window(WindowOptions::default(), |window, cx| {
                window.set_window_title(scn_core::app_name());
                cx.new(|_| Empty)
            });
            cx.spawn(async move |cx| {
                opening.await.expect("failed to open the Scenima window");
                cx.update(|cx| cx.activate(true));
            })
            .detach();
        });
}
