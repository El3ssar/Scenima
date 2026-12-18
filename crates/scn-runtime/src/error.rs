#[derive(Debug, thiserror::Error)]
pub enum Error {
    #[error(transparent)]
    Io(#[from] std::io::Error),
    #[error("cannot locate app data directory, set SCENIMA_HOME")]
    Home,
    #[error("cannot run uv (set SCENIMA_UV or put uv on PATH): {0}")]
    Uv(#[source] std::io::Error),
    #[error("uv sync --frozen failed with {0}")]
    Sync(std::process::ExitStatus),
    #[error("at least one worker is required")]
    EmptyPool,
    #[error("worker request timed out")]
    Timeout,
    #[error("worker exited without replying")]
    Exited,
    #[error("invalid worker reply: {0}")]
    Protocol(String),
    #[error("worker error {code}: {message}")]
    Worker { code: i64, message: String },
}
