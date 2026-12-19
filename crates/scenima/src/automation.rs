use crate::{app::Editor, present::Key};
use anyhow::{Result, bail, ensure};
use gpui::{AsyncApp, WindowHandle};
use serde::Deserialize;
use serde_json::{Value, json};
use std::{
    cell::RefCell,
    path::PathBuf,
    rc::Rc,
    time::{Duration, Instant},
};

#[derive(Clone)]
pub struct Events(Option<Rc<RefCell<Vec<String>>>>);

pub fn fatal(error: anyhow::Error) -> ! {
    println!(
        "{}",
        json!({"event":"error","message":format!("{error:#}")})
    );
    std::process::exit(1)
}

impl Events {
    pub fn new(enabled: bool) -> Self {
        Self(enabled.then(Default::default))
    }
    pub fn emit(&self, value: Value) {
        if let Some(queue) = &self.0 {
            println!("{value}");
            queue
                .borrow_mut()
                .push(value["event"].as_str().unwrap().to_owned());
        }
    }
    pub fn error(&self, error: anyhow::Error) -> String {
        if self.0.is_some() {
            fatal(error)
        }
        tracing::error!(%error,"Scenima operation failed");
        format!("{error:#}")
    }
    pub fn forget(&self, name: &str) {
        if let Some(queue) = &self.0 {
            queue.borrow_mut().retain(|e| e != name)
        }
    }
}

#[derive(Deserialize)]
#[serde(untagged, deny_unknown_fields)]
enum Action {
    New { new_deck: PathBuf, title: String },
    Import { import_slide: PathBuf },
    Open { open: PathBuf },
    Save { save: bool },
    Dismiss { dismiss_notice: bool },
    Select { select: (String, usize) },
    Present { present: u64 },
    Key { key: Key },
    Wait { wait_for: String, timeout_ms: u64 },
    Sleep { sleep_ms: u64 },
    Quit { quit: bool },
}

#[derive(Deserialize)]
pub struct Script(Vec<Action>);

impl Script {
    pub fn read(path: &str) -> Result<Self> {
        Ok(serde_json::from_slice(&std::fs::read(path)?)?)
    }
    pub async fn run(
        self,
        handle: WindowHandle<Editor>,
        events: Events,
        cx: &mut AsyncApp,
    ) -> Result<()> {
        for action in self.0 {
            match action {
                Action::Wait {
                    wait_for,
                    timeout_ms,
                } => {
                    let start = Instant::now();
                    let limit = Duration::from_millis(timeout_ms);
                    loop {
                        let found = {
                            let mut queue = events.0.as_ref().unwrap().borrow_mut();
                            queue
                                .iter()
                                .position(|e| *e == wait_for)
                                .map(|i| queue.remove(i))
                        };
                        if found.is_some() {
                            break;
                        }
                        ensure!(start.elapsed() < limit, "Timed out waiting for {wait_for}");
                        cx.background_executor()
                            .timer(Duration::from_millis(10))
                            .await;
                    }
                }
                Action::Sleep { sleep_ms } => {
                    cx.background_executor()
                        .timer(Duration::from_millis(sleep_ms))
                        .await
                }
                Action::Quit { quit } => {
                    ensure!(quit, "expected quit: true");
                    break;
                }
                Action::Key { key } => {
                    let show = handle.update(cx, |editor, _, _| editor.presentation.handle())??;
                    show.update(cx, |show, window, cx| show.key(key, window, cx))?;
                }
                other => handle.update(cx, |editor, _, cx| match other {
                    Action::New { new_deck, title } => editor.create(new_deck, title, cx),
                    Action::Open { open } => editor.open(open, cx),
                    Action::Save { save } => {
                        ensure!(save, "expected save: true");
                        editor.save()
                    }
                    Action::Import { import_slide } => editor.import(import_slide, cx),
                    Action::Dismiss { dismiss_notice } => {
                        ensure!(dismiss_notice, "expected dismiss_notice: true");
                        editor.dismiss_notice(cx)
                    }
                    Action::Select { select } => editor.select(select, cx),
                    Action::Present { present } => editor.present(present.into(), cx),
                    _ => bail!("unexpected action"),
                })??,
            }
        }
        Ok(())
    }
}

#[test]
fn accepts_script_actions_and_rejects_ambiguous_commands() {
    let script: Script = serde_json::from_value(serde_json::json!([
        {"new_deck":"test.scn","title":"Test"},
        {"import_slide":"hello.py"},
        {"save":true},
        {"select":["hello",0]},
        {"wait_for":"frame_shown","timeout_ms":5000},
        {"present":1},
        {"key":"space"},
        {"sleep_ms":100},
        {"key":"escape"},
        {"dismiss_notice":true},
        {"quit":true}
    ]))
    .unwrap();
    assert_eq!(script.0.len(), 11);
    assert!(serde_json::from_str::<Script>(r#"[{"key":"escape","quit":true}]"#).is_err());
    assert!(serde_json::from_str::<Script>(r#"[{"key":"unknown"}]"#).is_err());
}
