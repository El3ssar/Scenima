//! Install the embedded runtime and run trusted code in isolated worker processes.
mod error;
mod install;
mod pool;
mod rpc;

pub use error::Error;
pub use install::{Runtime, VERSION, home, install};
pub use pool::Pool;
