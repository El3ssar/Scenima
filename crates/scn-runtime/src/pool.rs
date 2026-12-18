use crate::{Error, Runtime, rpc};
use serde_json::{Value, json};
use std::{
    collections::VecDeque,
    io::{BufRead, BufReader, Write},
    process::{Child, Command, Stdio},
    sync::{
        Condvar, Mutex,
        mpsc::{self, Receiver, RecvTimeoutError, Sender},
    },
    thread,
    time::{Duration, Instant},
};

/// Each slot is either unstarted or owns one idle worker. Concurrent callers
/// borrow slots exclusively, without holding the queue lock during I/O.
pub struct Pool {
    runtime: Runtime,
    idle: Mutex<VecDeque<Option<Worker>>>,
    available: Condvar,
}

impl Pool {
    pub fn new(runtime: Runtime, size: usize) -> Result<Self, Error> {
        if size == 0 {
            return Err(Error::EmptyPool);
        }
        Ok(Self {
            runtime,
            idle: Mutex::new((0..size).map(|_| None).collect()),
            available: Condvar::new(),
        })
    }

    /// The timeout includes waiting for a slot and starting a cold process.
    pub fn call(&self, method: &str, params: Value, timeout: Duration) -> Result<Value, Error> {
        let start = Instant::now();
        let mut idle = self.idle.lock().unwrap();
        while idle.is_empty() {
            let remaining = timeout.checked_sub(start.elapsed()).ok_or(Error::Timeout)?;
            idle = self.available.wait_timeout(idle, remaining).unwrap().0;
        }
        if start.elapsed() >= timeout {
            // We may have consumed the only wakeup for this idle slot.
            self.available.notify_one();
            return Err(Error::Timeout);
        }
        let mut slot = idle.pop_front().unwrap();
        drop(idle);

        let result = (|| {
            if slot.is_none() {
                slot = Some(Worker::spawn(&self.runtime)?);
            }
            let worker = slot.as_mut().unwrap();
            worker.send(method, params)?;
            worker.receive(timeout.saturating_sub(start.elapsed()))
        })();

        // A well-formed remote exception leaves the stream in sync.
        if method == "shutdown" || !matches!(result, Ok(_) | Err(Error::Worker { .. })) {
            if let Some(worker) = &slot {
                tracing::debug!(pid = worker.child.id(), "retiring worker");
            }
            slot = None;
        }
        self.idle.lock().unwrap().push_back(slot);
        self.available.notify_one();
        result
    }
}

impl Drop for Pool {
    fn drop(&mut self) {
        let workers = self.idle.get_mut().unwrap();
        let start = Instant::now();
        for worker in workers.iter_mut().flatten() {
            let _ = worker.send("shutdown", json!({}));
        }
        for worker in workers.iter_mut().flatten() {
            while start.elapsed() < Duration::from_secs(5) {
                if !matches!(worker.child.try_wait(), Ok(None)) {
                    break;
                }
                thread::sleep(Duration::from_millis(10));
            }
        }
        // Worker::drop kills and reaps any remaining processes.
    }
}

struct Worker {
    child: Child,
    _cwd: tempfile::TempDir,
    requests: Sender<String>,
    replies: Receiver<Result<String, Error>>,
    id: u64,
}

impl Worker {
    fn spawn(runtime: &Runtime) -> Result<Self, Error> {
        let cwd = tempfile::tempdir()?;
        let mut child = Command::new(runtime.python())
            .args(["-m", "scenima.worker"])
            .env("PYTHONPATH", runtime.root.join("src"))
            .current_dir(cwd.path())
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .spawn()?;
        tracing::debug!(pid = child.id(), "started worker");
        let mut stdin = child.stdin.take().unwrap();
        let mut stdout = BufReader::new(child.stdout.take().unwrap());
        let (requests, incoming) = mpsc::channel::<String>();
        let (outgoing, replies) = mpsc::channel();
        // Keep both blocking pipe operations off the caller's thread. Killing
        // the child releases the pipes even if it never read a large request.
        thread::spawn(move || {
            for request in incoming {
                let result = (|| {
                    stdin
                        .write_all(request.as_bytes())
                        .map_err(|_| Error::Exited)?;
                    stdin.flush()?;
                    let mut line = String::new();
                    if stdout.read_line(&mut line)? == 0 {
                        return Err(Error::Exited);
                    }
                    Ok(line)
                })();
                if outgoing.send(result).is_err() {
                    break;
                }
            }
        });
        Ok(Self {
            child,
            _cwd: cwd,
            requests,
            replies,
            id: 0,
        })
    }

    fn send(&mut self, method: &str, params: Value) -> Result<(), Error> {
        self.id += 1;
        self.requests
            .send(rpc::request(self.id, method, params))
            .map_err(|_| Error::Exited)
    }

    fn receive(&self, timeout: Duration) -> Result<Value, Error> {
        let line = self
            .replies
            .recv_timeout(timeout)
            .map_err(|err| match err {
                RecvTimeoutError::Timeout => Error::Timeout,
                RecvTimeoutError::Disconnected => Error::Exited,
            })??;
        rpc::reply(self.id, &line)
    }
}

impl Drop for Worker {
    fn drop(&mut self) {
        let _ = self.child.kill();
        let _ = self.child.wait();
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn expired_caller_passes_the_only_slot_to_another_waiter() {
        let runtime = Runtime {
            root: Default::default(),
            installed: false,
        };
        let pool = Pool::new(runtime, 1).unwrap();
        let slot = pool.idle.lock().unwrap().pop_front().unwrap();
        let (ready, waiting) = mpsc::channel();

        thread::scope(|scope| {
            scope.spawn(|| {
                let mut idle = pool.idle.lock().unwrap();
                ready.send(()).unwrap();
                while idle.is_empty() {
                    let (guard, status) = pool
                        .available
                        .wait_timeout(idle, Duration::from_secs(1))
                        .unwrap();
                    assert!(!status.timed_out(), "idle slot was never signalled");
                    idle = guard;
                }
            });

            waiting.recv().unwrap();
            // The waiter releases the lock when it starts waiting. Model a
            // return where the expired caller got the original notification.
            pool.idle.lock().unwrap().push_back(slot);
            assert!(matches!(
                pool.call("ping", json!({}), Duration::ZERO),
                Err(Error::Timeout)
            ));
        });
    }
}
