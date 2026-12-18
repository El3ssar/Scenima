use scn_core::Deck;
use scn_export::{Error, export_html};

#[test]
fn unseen_deck_reaches_renderer_without_being_remembered() {
    let dir = tempfile::tempdir().unwrap();
    let home = dir.path();
    let source = home.join("deck.scn");
    let output = home.join("deck.html");
    let mut deck = Deck::create("Original");
    deck.set_lib("extra.py", b"VALUE = 1".to_vec()).unwrap();
    deck.save(&source).unwrap();

    // The empty deck reaches the renderer without needing a Python worker.
    assert!(matches!(
        export_html(&source, &output, home),
        Err(Error::Runtime(_))
    ));
    assert!(!output.exists());
    assert!(!home.join("runtime").exists());
    assert!(!home.join("known.json").exists());
}
