use scn_core::Deck;
use scn_runtime::{
    Error,
    render::{Completed, Options, Renderer},
};
use std::{
    path::{Path, PathBuf},
    time::Duration,
};

fn test_home(temp: &Path) -> PathBuf {
    // Reuse the walking-skeleton installation when running the checks together.
    std::env::var_os("WS_WORK")
        .map(|work| PathBuf::from(work).join("home"))
        .unwrap_or_else(|| temp.to_owned())
}

#[test]
#[ignore = "requires uv and the pinned Python environment"]
fn warm_render_needs_no_worker_and_timeout_leaves_no_entries() {
    let home = tempfile::tempdir().unwrap();
    let runtime = test_home(home.path());
    let mut deck = Deck::create("Hello");
    deck.import_slide("../../tests/walking-skeleton/fixtures/hello.py")
        .unwrap();
    let dir = tempfile::tempdir().unwrap();
    deck.extract(dir.path()).unwrap();
    let cache = tempfile::tempdir().unwrap();
    let mut cold = Renderer::new(&runtime, cache.path(), Duration::from_secs(300));
    let mut zero = Renderer::new(&runtime, cache.path(), Duration::ZERO);
    let options = || Options {
        visible: Some(("hello", 1)),
        ..Options::default()
    };
    assert!(matches!(
        zero.render(&deck, dir.path(), options()),
        Err(Error::Timeout)
    ));
    assert!(cache.path().read_dir().unwrap().next().is_none());
    let first = cold.render(&deck, dir.path(), options()).unwrap();
    assert_eq!(first.order[0], "frame hello 1");
    assert!(
        first.slides[0]
            .steps
            .iter()
            .all(|s| !s.frame_cached && !s.clip_cached)
    );
    let bare = tempfile::tempdir().unwrap();
    let second = Renderer::new(bare.path(), cache.path(), Duration::ZERO)
        .render(&deck, dir.path(), options())
        .unwrap();
    assert!(!bare.path().join("runtime").exists());
    assert_eq!(second.descriptions[0].title, "Hello");
    assert!(second.descriptions[0].steps[0].autoplay);
    assert!(
        second.slides[0]
            .steps
            .iter()
            .all(|s| s.frame_cached && s.clip_cached)
    );
}

#[test]
#[ignore = "requires uv and the pinned Python environment"]
fn visible_frame_is_readable_before_reprioritizing_the_next_job() {
    let home = tempfile::tempdir().unwrap();
    let runtime = test_home(home.path());
    let mut deck = Deck::create("Navigation");
    let source = home.path().join("navigation.py");
    std::fs::write(
        &source,
        r#"from scenima import Slide

class Navigation(Slide):
    def script(self):
        self.start()
        self.click("second")
        self.click("third")
"#,
    )
    .unwrap();
    deck.import_slide(source).unwrap();
    let dir = tempfile::tempdir().unwrap();
    deck.extract(dir.path()).unwrap();
    let cache = tempfile::tempdir().unwrap();
    let mut renderer = Renderer::new(&runtime, cache.path(), Duration::from_secs(300));
    let options = Options {
        visible: Some(("navigation", 2)),
        ..Options::default()
    };
    let mut seen = Vec::new();
    let report = renderer
        .render_with(&deck, dir.path(), options, |event| {
            match event {
                Completed::Loaded(_, _) => {}
                Completed::Frame(slide, step) => {
                    let png = std::fs::read(&slide.steps[step].frame).unwrap();
                    assert!(png.starts_with(b"\x89PNG\r\n\x1a\n"));
                    assert!(slide.steps.iter().all(|s| !s.clip.exists()));
                    seen.push(step);
                    if seen.len() == 1 {
                        assert!(!slide.steps[0].frame.exists());
                        assert!(!slide.steps[1].frame.exists());
                        return Some((slide.id.clone(), 1));
                    }
                }
                Completed::Clips(slide) => assert!(slide.steps.iter().all(|s| s.clip.is_file())),
            }
            None
        })
        .unwrap();
    assert_eq!(seen, [2, 1, 0]);
    assert_eq!(report.order.last().unwrap(), "clips navigation");
}

#[test]
#[ignore = "requires uv and the pinned Python environment"]
fn broken_slide_does_not_prevent_caching_a_good_slide() {
    let home = tempfile::tempdir().unwrap();
    let runtime = test_home(home.path());
    let mut deck = Deck::create("Mixed");
    for name in ["broken", "hello"] {
        deck.import_slide(format!("../../tests/walking-skeleton/fixtures/{name}.py"))
            .unwrap();
    }
    let dir = tempfile::tempdir().unwrap();
    deck.extract(dir.path()).unwrap();
    let cache = tempfile::tempdir().unwrap();
    let mut renderer = Renderer::new(&runtime, cache.path(), Duration::from_secs(300));
    assert!(matches!(
        renderer.render(&deck, dir.path(), Options::default()),
        Err(Error::Worker {message, ..}) if message.contains("fails on purpose")
    ));
    let mut zero = Renderer::new(&runtime, cache.path(), Duration::ZERO);
    let options = Options {
        slide: Some("hello"),
        ..Options::default()
    };
    let report = zero.render(&deck, dir.path(), options).unwrap();
    assert_eq!(report.slides[0].steps.len(), 2);
    assert!(
        report.slides[0]
            .steps
            .iter()
            .all(|s| s.frame_cached && s.clip_cached)
    );
}
