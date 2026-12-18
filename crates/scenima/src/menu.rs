use crate::app::Editor;
use anyhow::Result;
use gpui::{App, Context, KeyBinding, Menu, MenuItem, PathPromptOptions, actions};
use std::path::PathBuf;

actions!(scenima, [NewDeck, Open, Save, Import, Present, Quit]);
pub fn init(cx: &mut App) {
    cx.bind_keys([
        KeyBinding::new("cmd-n", NewDeck, None),
        KeyBinding::new("cmd-o", Open, None),
        KeyBinding::new("cmd-s", Save, None),
        KeyBinding::new("cmd-enter", Present, None),
        KeyBinding::new("cmd-q", Quit, None),
    ]);
    cx.on_action(|_: &Quit, cx| cx.quit());
    cx.set_menus([
        Menu::new("Scenima").items([MenuItem::action("Quit Scenima", Quit)]),
        Menu::new("File").items([
            MenuItem::action("New deck…", NewDeck),
            MenuItem::action("Open…", Open),
            MenuItem::action("Save", Save),
            MenuItem::action("Import slide (.py)…", Import),
            MenuItem::separator(),
            MenuItem::action("Present", Present),
        ]),
    ]);
}

#[derive(Clone, Copy)]
pub enum Dialog {
    New,
    Open,
    Import,
}

pub fn prompt(dialog: Dialog, cx: &mut Context<Editor>) {
    let choice = cx.spawn(async move |_, cx| -> Result<Option<PathBuf>> {
        if matches!(dialog, Dialog::New) {
            let home = std::env::home_dir().unwrap_or_default();
            cx.update(|cx| cx.prompt_for_new_path(&home, Some("Untitled.scn")))
                .await?
        } else {
            let paths = cx
                .update(|cx| {
                    cx.prompt_for_paths(PathPromptOptions {
                        files: true,
                        directories: false,
                        multiple: false,
                        prompt: None,
                    })
                })
                .await??;
            Ok(paths.and_then(|paths| paths.into_iter().next()))
        }
    });
    cx.spawn(async move |this, cx| {
        let result = choice.await;
        let _ = this.update(cx, |editor, cx| {
            let result = result.and_then(|path| {
                let Some(mut path) = path else { return Ok(()) };
                match dialog {
                    Dialog::New => {
                        if path.extension().is_none() {
                            path.set_extension("scn");
                            anyhow::ensure!(
                                !path.try_exists()?,
                                "A deck with that name already exists"
                            );
                        }
                        let title = path
                            .file_stem()
                            .unwrap_or_default()
                            .to_string_lossy()
                            .into_owned();
                        editor.create(path, title, cx)
                    }
                    Dialog::Open => editor.open(path, cx),
                    Dialog::Import => editor.import(path, cx),
                }
            });
            if let Err(e) = result {
                editor.fail(e, cx)
            }
        });
    })
    .detach();
}
