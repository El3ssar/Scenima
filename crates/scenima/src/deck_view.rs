use crate::{
    app::{CODE_NOTICE, Editor},
    menu::{self, Dialog},
};
use gpui::{Div, Stateful, Window, div, img, prelude::*, px, rgb};
use serde_json::json;

fn button(label: String, selected: bool) -> Stateful<Div> {
    div()
        .id(gpui::SharedString::from(label.clone()))
        .px_3()
        .py_2()
        .rounded_md()
        .bg(rgb(if selected { 0x365387 } else { 0x262b35 }))
        .hover(|style| style.bg(rgb(0x394659)))
        .cursor_pointer()
        .child(label)
}
impl Editor {
    fn start(&mut self, window: &mut Window, cx: &mut Context<Self>) {
        if let Some(id) = self.display.or_else(|| window.display(cx).map(|d| d.id()))
            && let Err(e) = self.present(id, cx)
        {
            self.fail(e, cx)
        }
    }
}
impl Render for Editor {
    fn render(&mut self, window: &mut Window, cx: &mut Context<Self>) -> impl IntoElement {
        let mut root = div()
            .flex()
            .flex_col()
            .size_full()
            .bg(rgb(0x11141b))
            .text_color(rgb(0xe5eaf2))
            .text_sm()
            .gap_3()
            .p_4()
            .track_focus(&self.focus)
            .on_action(cx.listener(|_, _: &menu::NewDeck, _, cx| menu::prompt(Dialog::New, cx)))
            .on_action(cx.listener(|_, _: &menu::Open, _, cx| menu::prompt(Dialog::Open, cx)));
        let mut bar = div()
            .flex()
            .items_center()
            .gap_2()
            .child(
                button("New deck…".into(), false)
                    .on_click(cx.listener(|_, _, _, cx| menu::prompt(Dialog::New, cx))),
            )
            .child(
                button("Open…".into(), false)
                    .on_click(cx.listener(|_, _, _, cx| menu::prompt(Dialog::Open, cx))),
            );
        if self.path.is_some() {
            root = root.on_action(
                cx.listener(|_, _: &menu::Import, _, cx| menu::prompt(Dialog::Import, cx)),
            );
            bar = bar.child(
                button("Import slide (.py)…".into(), false)
                    .on_click(cx.listener(|_, _, _, cx| menu::prompt(Dialog::Import, cx))),
            );
        }
        let target = self.display.or_else(|| window.display(cx).map(|d| d.id()));
        bar = bar.child(div().flex_1()).child("Display");
        for display in cx.displays() {
            let id = display.id();
            let size = display.bounds().size;
            bar = bar.child(
                button(
                    format!(
                        "{} · {}×{}",
                        u64::from(id),
                        size.width.as_f32(),
                        size.height.as_f32()
                    ),
                    Some(id) == target,
                )
                .on_click(cx.listener(move |editor, _, _, cx| {
                    editor.display = Some(id);
                    cx.notify()
                })),
            );
        }
        if !self.slides.is_empty() {
            root = root.on_action(
                cx.listener(|editor, _: &menu::Present, window, cx| editor.start(window, cx)),
            );
            bar = bar.child(
                button("Present".into(), true)
                    .on_click(cx.listener(|editor, _, window, cx| editor.start(window, cx))),
            );
        } else {
            bar = bar.child(div().text_color(rgb(0x858d9c)).child("Present"))
        }
        let mut slides = div()
            .id("slides")
            .flex()
            .flex_col()
            .gap_1()
            .overflow_y_scroll()
            .w(px(190.))
            .child("Slides");
        let mut steps = div()
            .id("steps")
            .flex()
            .gap_2()
            .overflow_x_scroll()
            .child("Steps");
        for (i, slide) in self.slides.iter().enumerate() {
            let selected = self.selection.0 == slide.id;
            let id = slide.id.clone();
            slides = slides.child(button(format!("{}   {}", i + 1, id), selected).on_click(
                cx.listener(move |editor, _, _, cx| {
                    if let Err(e) = editor.select((id.clone(), 0), cx) {
                        editor.fail(e, cx)
                    }
                }),
            ));
            if selected {
                for (j, step) in slide.steps.iter().enumerate() {
                    let id = slide.id.clone();
                    steps = steps.child(
                        button(format!("{j}   {}", step.name), self.selection.1 == j)
                            .flex_none()
                            .on_click(cx.listener(move |editor, _, _, cx| {
                                if let Err(e) = editor.select((id.clone(), j), cx) {
                                    editor.fail(e, cx)
                                }
                            })),
                    );
                }
            }
        }
        let mut canvas = div()
            .flex()
            .flex_1()
            .min_w_0()
            .items_center()
            .justify_center()
            .bg(rgb(0x080a0f));
        if let Some(path) = self.frames.get(&self.selection) {
            // A completed render only guarantees the file is on disk. Wait
            // for GPUI's image loader before announcing the canvas frame.
            match window.get_asset::<gpui::ImgResourceLoader>(&path.clone().into(), cx) {
                Some(Ok(image)) => {
                    canvas = canvas.child(img(image).size_full());
                    if !self.announced {
                        self.announced = true;
                        self.events.emit(json!({
                            "event":"frame_shown",
                            "slide":self.selection.0,
                            "step":self.selection.1,
                            "png":path
                        }));
                    }
                }
                Some(Err(e)) => {
                    let message = self.events.error(anyhow::anyhow!("Cannot load frame: {e}"));
                    canvas = canvas.child(message);
                }
                None => window.request_animation_frame(),
            }
        } else {
            canvas = canvas.child(self.status.clone())
        }
        root = root.child(bar);
        if self.notice_visible {
            root = root.child(
                div()
                    .flex()
                    .flex_none()
                    .items_center()
                    .gap_3()
                    .px_3()
                    .py_2()
                    .rounded_md()
                    .bg(rgb(0x40331e))
                    .child(
                        div()
                            .flex_1()
                            .min_w_0()
                            .text_color(rgb(0xffe6b0))
                            .child(CODE_NOTICE),
                    )
                    .child(
                        button("Dismiss".into(), false)
                            .flex_none()
                            .on_click(cx.listener(|editor, _, _, cx| {
                                if let Err(e) = editor.dismiss_notice(cx) {
                                    editor.fail(e, cx)
                                }
                            })),
                    ),
            );
        }
        root.child(
            div()
                .flex()
                .flex_1()
                .min_h_0()
                .gap_3()
                .child(slides)
                .child(canvas),
        )
        .child(steps)
        .child(div().text_color(rgb(0xb7c4da)).child(self.status.clone()))
    }
}
