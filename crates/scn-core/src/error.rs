use thiserror::Error;

pub type Result<T> = std::result::Result<T, Error>;

#[derive(Debug, Error)]
pub enum Error {
    #[error(transparent)]
    Io(#[from] std::io::Error),
    #[error(transparent)]
    Zip(#[from] zip::result::ZipError),
    #[error("invalid JSON: {0}")]
    Json(#[from] serde_json::Error),
    #[error("invalid theme: {0}")]
    Theme(#[from] toml::de::Error),
    #[error("invalid deck: {0}")]
    Invalid(String),
    #[error("newer format (version {0})")]
    Newer(u64),
}
