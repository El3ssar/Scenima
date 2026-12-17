use spike_worker::{Error, WorkerClient};
use std::path::Path;

#[test]
#[ignore = "requires the uv worker environment and TeX"]
fn renders_panel_after_first_click() -> Result<(), Error> {
    let file = Path::new(env!("CARGO_MANIFEST_DIR"))
        .join("../../tests/risk-spikes/fixtures/worker_slide.py");
    let dir = tempfile::tempdir()?;
    let out = dir.path().join("frame.png");
    let mut worker = WorkerClient::spawn()?;
    assert!(matches!(
        worker.render_frame(&file, "Missing", 0, &out),
        Err(Error::Worker(_))
    ));
    let frame = worker.render_frame(&file, "Probe", 1, &out)?;
    assert_eq!(frame.png, out);
    assert!(out.is_file());
    assert_eq!((frame.width, frame.height), (1920, 1080));
    let panel = frame.objects.iter().find(|o| o.name == "panel").unwrap();
    assert!(panel.visible);
    for (actual, expected) in [
        (panel.x, 960.0),
        (panel.y, 340.0),
        (panel.w, 400.0),
        (panel.h, 200.0),
    ] {
        assert!((actual - expected).abs() < 0.01, "{panel:?}");
    }
    worker.shutdown()
}
