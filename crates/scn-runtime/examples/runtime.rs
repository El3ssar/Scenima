use scn_runtime::{Error, Pool, VERSION, install};
use serde_json::{Value, json};
use std::{
    env,
    process::ExitCode,
    thread,
    time::{Duration, Instant},
};

type Result<T> = std::result::Result<T, Box<dyn std::error::Error>>;
const TIMEOUT: Duration = Duration::from_secs(300);

fn main() -> ExitCode {
    match run() {
        Ok(value) => {
            println!("{value}");
            ExitCode::SUCCESS
        }
        Err(err) => {
            eprintln!("{err}");
            ExitCode::FAILURE
        }
    }
}

fn run() -> Result<Value> {
    let args: Vec<_> = env::args().skip(1).collect();
    let [cmd, flag, home, rest @ ..] = args.as_slice() else {
        return Err("usage: runtime COMMAND --home HOME [ARGS]".into());
    };
    if flag != "--home" {
        return Err("expected --home HOME".into());
    }
    let start = Instant::now();
    let runtime = install(home)?;
    let workers = match rest {
        [flag, n, ..] if flag == "--workers" => n.parse()?,
        _ => 1,
    };
    let pool = Pool::new(runtime.clone(), workers)?;
    match (cmd.as_str(), rest) {
        ("install", []) => {
            let v = pool.call("ping", json!({}), TIMEOUT)?;
            Ok(
                json!({"installed":runtime.installed,"version":VERSION,"venv":runtime.venv(),
                "python":v["python"],"manim":v["manim"],"scenima":v["scenima"],"ms":start.elapsed().as_millis()}),
            )
        }
        ("call", [method, params]) => {
            Ok(pool.call(method, serde_json::from_str(params)?, TIMEOUT)?)
        }
        ("ping", [w, _, r, n]) if w == "--workers" && r == "--requests" => {
            let count: usize = n.parse()?;
            let start = Instant::now();
            let pids = thread::scope(|scope| {
                let jobs: Vec<_> = (0..workers.min(count))
                    .map(|i| {
                        let pool = &pool;
                        scope.spawn(move || {
                            (i..count)
                                .step_by(workers)
                                .map(|_| ping(pool))
                                .collect::<std::result::Result<Vec<_>, Error>>()
                        })
                    })
                    .collect();
                let mut pids = Vec::new();
                for job in jobs {
                    pids.extend(job.join().unwrap()?);
                }
                Ok::<_, Error>(pids)
            })?;
            Ok(json!({"answers":pids.len(),"pids":pids,"ms":start.elapsed().as_millis()}))
        }
        ("drop", [w, _]) if w == "--workers" => {
            let pids = (0..workers)
                .map(|_| ping(&pool))
                .collect::<std::result::Result<Vec<_>, _>>()?;
            drop(pool);
            Ok(json!({"pids":pids}))
        }
        ("deadline", [s, seconds, d, deadline]) if s == "--seconds" && d == "--deadline" => {
            let timeout = Duration::try_from_secs_f64(deadline.parse()?)?;
            probe(
                &pool,
                "debug.sleep",
                json!({"seconds":seconds.parse::<f64>()?}),
                timeout,
            )
        }
        ("crash", []) => probe(&pool, "debug.exit", json!({"code":1}), TIMEOUT),
        ("protocol", []) => probe(&pool, "debug.garbage", json!({}), TIMEOUT),
        _ => Err("invalid runtime command or arguments".into()),
    }
}

fn ping(pool: &Pool) -> std::result::Result<u64, Error> {
    pool.call("ping", json!({}), TIMEOUT)?["pid"]
        .as_u64()
        .ok_or_else(|| Error::Protocol("missing pid".into()))
}

fn probe(pool: &Pool, method: &str, params: Value, timeout: Duration) -> Result<Value> {
    let before = ping(pool)?;
    let start = Instant::now();
    let result = pool.call(method, params, timeout);
    let ms = start.elapsed().as_millis();
    let flag = match (method, result) {
        ("debug.sleep", Err(Error::Timeout)) => "timed_out",
        ("debug.exit", Err(Error::Exited)) => "crashed",
        ("debug.garbage", Err(Error::Protocol(_))) => "broken",
        (_, Err(err)) => return Err(err.into()),
        (_, Ok(_)) => return Err("expected the request to fail".into()),
    };
    let after = ping(pool)?;
    Ok(json!({(flag):true,"replaced":before!=after,"answers_after":1,"ms":ms}))
}
