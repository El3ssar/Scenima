use scn_core::{Deck, trust};
use scn_export::{Error, export_html};

#[test]
fn changed_library_refused_before_runtime_or_output() {
    let dir = tempfile::tempdir().unwrap();
    let home = dir.path();
    let source = home.join("deck.scn");
    let output = home.join("deck.html");
    let mut deck = Deck::create("Original");
    trust::record_in(home, &deck).unwrap();
    deck.set_lib("extra.py", b"VALUE = 1".to_vec()).unwrap();
    deck.save(&source).unwrap();

    assert!(matches!(
        export_html(&source, &output, home),
        Err(Error::Untrusted)
    ));
    assert!(!output.exists());
    assert!(!home.join("runtime").exists());
    assert!(!home.join("cache").exists());
}
