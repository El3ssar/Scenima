//! Synchronous client for one warm worker. Only render trusted Python files.

use serde::Deserialize;
use serde_json::{Value, json};
use std::io::{self, BufRead, BufReader, Write};
use std::path::{Path, PathBuf};
use std::process::{Child, Command, Stdio};
use std::sync::mpsc::{self, Receiver, RecvTimeoutError};
use std::thread;
use std::time::{Duration, Instant};

/// How long a request may take before the worker is killed.
pub const DEFAULT_TIMEOUT: Duration = Duration::from_secs(120);
/// How long `Drop` waits for an idle worker to exit after EOF.
const EXIT_GRACE: Duration = Duration::from_secs(5);

#[derive(Debug, thiserror::Error)]
pub enum Error {
    #[error("worker I/O failed: {0}")]
    Io(#[from] io::Error),
    #[error("invalid worker JSON: {0}")]
    Json(#[from] serde_json::Error),
    #[error("expected reply {expected}, received {actual}")]
    UnexpectedId { expected: u64, actual: u64 },
    #[error("worker error: {0}")]
    Worker(String),
    #[error("worker gave no reply within {0:?}; it was killed")]
    Timeout(Duration),
    #[error("worker exited")]
    Exited,
}

#[derive(Debug, Deserialize)]
pub struct Frame {
    pub png: PathBuf,
    pub width: u32,
    pub height: u32,
    pub ms: f64,
    pub objects: Vec<ObjectBounds>,
}

#[derive(Debug, Deserialize)]
pub struct ObjectBounds {
    pub name: String,
    pub visible: bool,
    pub x: f64,
    pub y: f64,
    pub w: f64,
    pub h: f64,
}

#[derive(Deserialize)]
struct Reply {
    id: u64,
    #[serde(flatten)]
    outcome: Outcome,
}

#[derive(Deserialize)]
#[serde(rename_all = "lowercase")]
enum Outcome {
    Result(Value),
    Error { message: String },
}

pub struct WorkerClient {
    child: Child,
    replies: Receiver<io::Result<String>>,
    id: u64,
    timeout: Duration,
}

impl WorkerClient {
    pub fn spawn() -> Result<Self, Error> {
        let package = Path::new(env!("CARGO_MANIFEST_DIR")).join("python");
        let python = std::env::var_os("SCENIMA_SPIKE_PYTHON")
            .map(PathBuf::from)
            .unwrap_or_else(|| package.join(".venv/bin/python"));
        let mut child = Command::new(python)
            .args(["-m", "scenima_spike.worker"])
            .env("PYTHONPATH", package)
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .spawn()?;
        let stdout = BufReader::new(child.stdout.take().expect("piped stdout"));
        let (sender, replies) = mpsc::channel();
        // A reader thread lets call() wait with a deadline.
        thread::spawn(move || {
            for line in stdout.lines() {
                if sender.send(line).is_err() {
                    break;
                }
            }
        });
        Ok(Self {
            child,
            replies,
            id: 0,
            timeout: DEFAULT_TIMEOUT,
        })
    }

    /// Set how long one request may take before the worker is killed.
    pub fn with_timeout(mut self, timeout: Duration) -> Self {
        self.timeout = timeout;
        self
    }

    pub fn render_frame(
        &mut self,
        file: &Path,
        slide: &str,
        step: u32,
        out: &Path,
    ) -> Result<Frame, Error> {
        let params = json!({"file": file, "slide": slide, "step": step, "out": out});
        Ok(serde_json::from_value(self.call("render_frame", params)?)?)
    }

    pub fn shutdown(mut self) -> Result<(), Error> {
        self.call("shutdown", json!({}))?;
        Ok(())
    }

    fn call(&mut self, method: &str, params: Value) -> Result<Value, Error> {
        self.id += 1;
        let request = json!({"id": self.id, "method": method, "params": params});
        let input = self.child.stdin.as_mut().ok_or(Error::Exited)?;
        writeln!(input, "{request}")?;
        input.flush()?;

        let line = match self.replies.recv_timeout(self.timeout) {
            Ok(line) => line?,
            Err(RecvTimeoutError::Timeout) => {
                // A slide that never returns blocks the worker: stop it.
                let _ = self.child.kill();
                let _ = self.child.wait();
                return Err(Error::Timeout(self.timeout));
            }
            Err(RecvTimeoutError::Disconnected) => return Err(Error::Exited),
        };
        let reply: Reply = serde_json::from_str(&line)?;
        if reply.id != self.id {
            return Err(Error::UnexpectedId {
                expected: self.id,
                actual: reply.id,
            });
        }
        match reply.outcome {
            Outcome::Result(value) => Ok(value),
            Outcome::Error { message } => Err(Error::Worker(message)),
        }
    }
}

impl Drop for WorkerClient {
    fn drop(&mut self) {
        // Closing stdin sends EOF, which stops an idle worker. A busy one is
        // killed after a grace period so Drop never blocks indefinitely.
        drop(self.child.stdin.take());
        let deadline = Instant::now() + EXIT_GRACE;
        while Instant::now() < deadline {
            if let Ok(Some(_)) = self.child.try_wait() {
                return;
            }
            thread::sleep(Duration::from_millis(20));
        }
        let _ = self.child.kill();
        let _ = self.child.wait();
    }
}
