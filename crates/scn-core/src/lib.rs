mod error;
mod manifest;
mod scn;
pub mod trust;

pub use error::{Error, Result};
pub use manifest::{Manifest, Slide};
pub use scn::Deck;

pub fn app_name() -> &'static str {
    "Scenima"
}

#[cfg(test)]
mod tests {
    #[test]
    fn app_name_uses_display_capitalization() {
        assert_eq!(super::app_name(), "Scenima");
    }
}
