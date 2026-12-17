use std::ops::Range;

use gpui::{
    App, AppContext, Context, Entity, EntityInputHandler, IntoElement, Render, Window, relative,
};
use gpui_component::input::{Editor, EditorState};

pub struct SlideEditor(pub Entity<EditorState>);

impl SlideEditor {
    pub fn new(source: &'static str, window: &mut Window, cx: &mut App) -> Self {
        Self(cx.new(|cx| {
            EditorState::new(window, cx)
                .language("python")
                .default_value(source)
        }))
    }
}

impl Render for SlideEditor {
    fn render(&mut self, _: &mut Window, _: &mut Context<Self>) -> impl IntoElement {
        Editor::new(&self.0).h(relative(1.0))
    }
}

/// Apply a UTF-8 byte edit within an editor entity update. Retry after IME
/// composition ends, with the range recomputed against the committed text.
pub fn apply_patch(
    (state, window, cx): (&mut EditorState, &mut Window, &mut Context<EditorState>),
    byte_range: Range<usize>,
    new_text: &str,
) -> Result<(), &'static str> {
    let text = state.text();
    if byte_range.start > byte_range.end
        || byte_range.end > text.len()
        || !text.is_char_boundary(byte_range.start)
        || !text.is_char_boundary(byte_range.end)
    {
        return Err("invalid UTF-8 patch range");
    }
    if state.marked_text_range(window, cx).is_some() {
        return Err("IME composition in progress");
    }

    let mut selections = state.selections();
    state.set_selected_range(byte_range.clone(), cx);
    if state.selected_range() != byte_range {
        state.set_selections(selections, cx);
        return Err("editor clipped the patch range");
    }
    // replace records an atomic edit but leaves the caret after the replacement.
    state.replace(new_text.to_owned(), window, cx);
    let remap = |offset: usize| {
        if offset < byte_range.start {
            offset
        } else {
            byte_range.start + new_text.len() + offset.saturating_sub(byte_range.end)
        }
    };
    for (range, _) in &mut selections {
        // The end of a non-empty selection that touches the patch start stays
        // put: the edit is outside it. A caret there still follows the patch.
        let end = if range.start < range.end && range.end <= byte_range.start {
            range.end
        } else {
            remap(range.end)
        };
        *range = remap(range.start)..end;
    }
    state.set_selections(selections, cx);
    Ok(())
}
