use std::ops::Range;

use gpui::{Entity, EntityInputHandler, TestAppContext, VisualTestContext};
use gpui_component::input::{EditorState, Redo, Undo};
use spike_editor::{SlideEditor, apply_patch};

const SOURCE: &str = "π = 3\nx = 42";

struct Fixture<'a> {
    editor: Entity<EditorState>,
    cx: &'a mut VisualTestContext,
}

impl<'a> Fixture<'a> {
    fn new(cx: &'a mut TestAppContext, cursor: usize) -> Self {
        cx.update(gpui_component::init);
        let (view, cx) = cx.add_window_view(|window, cx| SlideEditor::new(SOURCE, window, cx));
        let editor = view.read_with(cx, |view, _| view.0.clone());
        cx.update(|window, cx| {
            editor.update(cx, |state, cx| {
                state.set_selected_range(cursor..cursor, cx);
                state.focus(window, cx);
            });
            window.draw(cx).clear(cx);
        });
        Self { editor, cx }
    }

    fn patch(&mut self, range: Range<usize>, text: &str) {
        self.cx.update(|window, cx| {
            self.editor.update(cx, |state, cx| {
                apply_patch((state, window, cx), range, text).unwrap();
            });
        });
    }

    fn cursor(&self) -> usize {
        self.editor.read_with(self.cx, |state, _| state.cursor())
    }

    fn assert_text(&self, expected: &str) {
        self.editor
            .read_with(self.cx, |state, _| assert_eq!(state.value(), expected));
    }
}

#[gpui::test]
fn patch_keeps_cursor_before(cx: &mut TestAppContext) {
    let mut f = Fixture::new(cx, 2);
    f.patch(11..13, "100");
    f.assert_text("π = 3\nx = 100");
    assert_eq!(f.cursor(), 2);
}

#[gpui::test]
fn patch_shifts_cursor_after(cx: &mut TestAppContext) {
    let mut f = Fixture::new(cx, SOURCE.len());
    f.patch(0..2, "angle");
    f.assert_text("angle = 3\nx = 42");
    assert_eq!(f.cursor(), SOURCE.len() + 3);
}

#[gpui::test]
fn patch_over_cursor_moves_it_to_end(cx: &mut TestAppContext) {
    let mut f = Fixture::new(cx, 12);
    f.patch(11..13, "2 * π");
    f.assert_text("π = 3\nx = 2 * π");
    assert_eq!(f.cursor(), 11 + "2 * π".len());
}

#[gpui::test]
fn patch_is_one_undo_step(cx: &mut TestAppContext) {
    let mut f = Fixture::new(cx, 0);
    f.patch(5..6, "3.14");
    f.patch(10..16, "x = π\ny = x");
    f.assert_text("π = 3.14\nx = π\ny = x");
    f.cx.dispatch_action(Undo);
    f.assert_text("π = 3.14\nx = 42");
}

#[gpui::test]
fn user_undo_survives_patch(cx: &mut TestAppContext) {
    let mut f = Fixture::new(cx, SOURCE.len());
    f.cx.simulate_input("0");
    f.assert_text("π = 3\nx = 420");
    f.patch(14..14, "1");
    f.assert_text("π = 3\nx = 4201");
    f.cx.dispatch_action(Undo);
    f.assert_text("π = 3\nx = 420");
    f.cx.dispatch_action(Undo);
    f.assert_text(SOURCE);
}

#[gpui::test]
fn redo_reapplies_patch(cx: &mut TestAppContext) {
    let mut f = Fixture::new(cx, SOURCE.len());
    f.patch(0..2, "pi");
    f.assert_text("pi = 3\nx = 42");
    assert_eq!(f.cursor(), SOURCE.len());
    f.cx.dispatch_action(Undo);
    f.assert_text(SOURCE);
    // Native history restores the temporary patch selection.
    assert_eq!(f.cursor(), 2);
    f.editor.read_with(f.cx, |state, _| {
        assert_eq!(state.selected_range(), 0..2);
    });
    f.cx.dispatch_action(Redo);
    f.assert_text("pi = 3\nx = 42");
    assert_eq!(f.cursor(), 2);
}

#[gpui::test]
fn patch_start_belongs_to_replacement(cx: &mut TestAppContext) {
    let mut f = Fixture::new(cx, 11);
    f.patch(11..13, "100");
    assert_eq!(f.cursor(), 14);
    f.patch(14..14, "0");
    assert_eq!(f.cursor(), 15);
}

#[gpui::test]
fn patch_maps_directed_selections(cx: &mut TestAppContext) {
    let mut f = Fixture::new(cx, 0);
    f.cx.update(|_, cx| {
        f.editor.update(cx, |state, cx| {
            state.set_selections(vec![(0..2, false), (11..13, true)], cx);
        });
    });
    f.patch(5..6, "3.14");
    f.editor.read_with(f.cx, |state, _| {
        assert_eq!(state.selections(), vec![(0..2, false), (14..16, true)]);
    });
}

#[gpui::test]
fn selection_ending_at_patch_start_is_not_extended(cx: &mut TestAppContext) {
    let mut f = Fixture::new(cx, 0);
    f.cx.update(|_, cx| {
        f.editor.update(cx, |state, cx| {
            state.set_selections(vec![(7..11, false)], cx);
        });
    });
    f.patch(11..13, "100");
    f.editor.read_with(f.cx, |state, _| {
        assert_eq!(state.selections(), vec![(7..11, false)]);
    });
}

#[gpui::test]
fn invalid_byte_ranges_leave_editor_unchanged(cx: &mut TestAppContext) {
    let f = Fixture::new(cx, 2);
    f.cx.update(|window, cx| {
        f.editor.update(cx, |state, cx| {
            for range in [1..2, 0..1, 0..SOURCE.len() + 1] {
                assert_eq!(
                    apply_patch((state, window, cx), range, "x"),
                    Err("invalid UTF-8 patch range")
                );
            }
        });
    });
    f.assert_text(SOURCE);
    assert_eq!(f.cursor(), 2);
}

#[gpui::test]
fn patch_refuses_marked_text(cx: &mut TestAppContext) {
    let f = Fixture::new(cx, SOURCE.len());
    f.cx.update(|window, cx| {
        f.editor.update(cx, |state, cx| {
            state.replace_and_mark_text_in_range(None, "あ", None, window, cx);
            assert_eq!(
                apply_patch((state, window, cx), 0..2, "pi"),
                Err("IME composition in progress")
            );
            assert!(state.marked_text_range(window, cx).is_some());
        });
    });
    f.assert_text("π = 3\nx = 42あ");
}
