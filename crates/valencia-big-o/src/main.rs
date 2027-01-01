//! Command line: year table, scaling table, data file, benchmark file.

use std::fmt::Write;
use std::process::ExitCode;
use std::time::{Instant, SystemTime, UNIX_EPOCH};

use valencia_big_o::complexity_bench::{Algorithm, Inputs, SIZES};
use valencia_big_o::{report, solar_ephemeris};

const USAGE: &str = "usage: valencia-big-o COMMAND
  year           table of the 365 days of 2027
  scaling [N]    operation counts; all-pairs runs up to size N (default 100000)
  facts          the key dates and values of the year
  export FILE    data for the video: JSON, identical on every run
  bench FILE [N] times up to size N (default 100000):
                 wall-clock times of this machine, JSON, different on every run";

/// The largest size of the scaling table.
const LARGEST: usize = SIZES[SIZES.len() - 1];
/// Repetitions of one timing; the file records the smallest and the median.
const ROUNDS: usize = 15;
/// Calls per repetition for the algorithms that finish in nanoseconds.
const FAST_CALLS: u32 = 100_000;

fn main() -> ExitCode {
    let args: Vec<String> = std::env::args().skip(1).collect();
    match run(&args) {
        Ok(()) => ExitCode::SUCCESS,
        Err(message) => {
            eprintln!("{message}");
            ExitCode::FAILURE
        }
    }
}

fn run(args: &[String]) -> Result<(), String> {
    let args: Vec<&str> = args.iter().map(String::as_str).collect();
    match args.as_slice() {
        ["export", path] => save(path, &report::data_json(LARGEST)),
        ["bench", path, limit @ ..] => save(path, &benchmark_json(size(limit)?)),
        other => print(&table(other)?),
    }
}

/// The commands that only print.
fn table(args: &[&str]) -> Result<String, String> {
    match args {
        ["year"] => Ok(report::year_table()),
        ["facts"] => Ok(report::facts()),
        ["scaling", limit @ ..] => Ok(scaling(size(limit)?)),
        _ => Err(USAGE.to_string()),
    }
}

/// The table, after a word to whoever waits for it.
fn scaling(limit: usize) -> String {
    if limit >= LARGEST {
        eprintln!(
            "comparing 5 billion pairs: some seconds with --release, more than a minute without"
        );
    }
    report::scaling_table(limit)
}

/// The largest size to run: the one argument, or the largest.
fn size(args: &[&str]) -> Result<usize, String> {
    match args {
        [] => Ok(LARGEST),
        [text] => (text.parse().ok())
            .filter(|n| (SIZES[0]..=LARGEST).contains(n))
            .ok_or_else(|| {
                format!(
                    "\"{text}\" is not a size: give a number from {} to {LARGEST}",
                    SIZES[0]
                )
            }),
        _ => Err(USAGE.to_string()),
    }
}

fn print(text: &str) -> Result<(), String> {
    use std::io::Write;
    std::io::stdout()
        .write_all(text.as_bytes())
        .map_err(|error| error.to_string())
}

fn save(path: &str, text: &str) -> Result<(), String> {
    std::fs::write(path, text).map_err(|error| format!("{path}: {error}"))
}

/// Smallest and median nanoseconds per call, and the number of repetitions.
fn time(inputs: &mut Inputs, algorithm: Algorithm, n: usize) -> (f64, f64, usize) {
    let fast = matches!(algorithm, Algorithm::Lookup | Algorithm::BinarySearch);
    let calls = if fast { FAST_CALLS } else { 1 };
    // One all-pairs run at the largest size takes seconds.
    let slow = algorithm == Algorithm::AllPairs && n > 10_000;
    let rounds = if slow { 3 } else { ROUNDS };
    let mut times: Vec<f64> = (0..rounds)
        .map(|_| {
            inputs.reset_sort();
            let start = Instant::now();
            for _ in 0..calls {
                std::hint::black_box(inputs.run(std::hint::black_box(algorithm)));
            }
            start.elapsed().as_nanos() as f64 / f64::from(calls)
        })
        .collect();
    times.sort_by(f64::total_cmp);
    (times[0], times[rounds / 2], rounds)
}

fn benchmark_json(limit: usize) -> String {
    let now = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map_or(0, |elapsed| elapsed.as_secs());
    let today = solar_ephemeris::date_of((now / 86_400) as i64);
    let read = |path: &str| std::fs::read_to_string(path).unwrap_or_default();
    let cpu = read("/proc/cpuinfo")
        .lines()
        .find_map(|line| line.strip_prefix("model name")?.split_once(": "))
        .map_or("unknown".to_string(), |(_, name)| name.trim().to_string());
    let load = read("/proc/loadavg");
    let load = load.split(' ').next().filter(|s| !s.is_empty());

    let mut rows = Vec::new();
    for n in SIZES.into_iter().filter(|&n| n <= limit) {
        let mut inputs = Inputs::new(n);
        for algorithm in Algorithm::ALL {
            inputs.reset_sort();
            let operations = inputs.run(algorithm);
            let (min, median, rounds) = time(&mut inputs, algorithm, n);
            rows.push(format!(
                "    {{\"algorithm\":\"{}\",\"n\":{n},\"operations\":{operations},\"min_ns\":{min:.1},\
                 \"median_ns\":{median:.1},\"rounds\":{rounds}}}",
                algorithm.name()
            ));
        }
    }
    let mut out = String::new();
    let _ = write!(
        out,
        "{{\n  \"note\": \"wall-clock times: one machine, one day, not reproducible\",\n  \
         \"date_utc\": \"{}\",\n  \"cpu\": \"{cpu}\",\n  \"target\": \"{}\",\n  \
         \"compiler\": \"{}\",\n  \"optimized\": {},\n  \"load_average_1min\": \"{}\",\n  \
         \"times\": [\n{}\n  ]\n}}\n",
        report::iso(today),
        env!("BUILD_TARGET"),
        env!("BUILD_RUSTC"),
        !cfg!(debug_assertions),
        load.unwrap_or("unknown"),
        rows.join(",\n"),
    );
    out
}
