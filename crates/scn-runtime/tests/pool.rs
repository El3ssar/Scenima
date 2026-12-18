use scn_runtime::{Error, Pool, install};
use serde_json::json;
use std::{thread, time::Duration};

#[test]
#[ignore = "requires uv and the pinned Python environment"]
fn concurrent_calls_share_a_deadline_budget_and_errors_preserve_workers() {
    let dir = tempfile::tempdir().unwrap();
    let runtime = install(dir.path()).unwrap();
    assert!(runtime.installed);
    assert!(!install(dir.path()).unwrap().installed);
    let pool = Pool::new(runtime, 2).unwrap();
    let ping = || {
        pool.call("ping", json!({}), Duration::from_secs(30))
            .unwrap()["pid"]
            .clone()
    };
    let first = ping();
    let second = ping();
    assert_ne!(first, second);

    // Both requests must finish before two consecutive sleeps could complete.
    thread::scope(|scope| {
        for _ in 0..2 {
            scope.spawn(|| {
                pool.call(
                    "debug.sleep",
                    json!({"seconds":1}),
                    Duration::from_millis(1600),
                )
                .unwrap();
            });
        }
    });
    for _ in 0..2 {
        assert!(matches!(
            pool.call("missing", json!({}), Duration::from_secs(5)),
            Err(Error::Worker { code: -32601, .. })
        ));
    }
    let after = [ping(), ping()];
    assert!(after.contains(&first) && after.contains(&second));
}
