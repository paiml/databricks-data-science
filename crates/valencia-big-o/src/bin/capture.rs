//! Saves frames of the film as PNG files.

use std::path::Path;
use std::process::ExitCode;
use std::time::Instant;

use valencia_big_o::browser::{Browser, Result};
use valencia_big_o::capture::frame_list;

const USAGE: &str = "usage: capture PAGE_DIR OUT_DIR FRAMES...
  FRAMES       numbers or ranges: 1200 7800 0-10799
  CHROME       the browser (default chrome-headless-shell)
  CHROME_ARGS  more arguments for it, separated by spaces";

fn run(page: &Path, out: &Path, frames: &[u32]) -> Result<()> {
    std::fs::create_dir_all(out)?;
    let mut browser = Browser::open(page, "?film", &[])?;
    browser.wait_for_page()?;
    println!("renderer: {}", browser.text("canvas().dataset.renderer"));
    let begin = Instant::now();
    for frame in frames {
        std::fs::write(out.join(format!("{frame:06}.png")), browser.frame(*frame)?)?;
    }
    let problems = browser.problems();
    if !problems.is_empty() {
        return Err(problems.join("\n").into());
    }
    let each = begin.elapsed().as_secs_f64() / frames.len() as f64;
    println!("{} frames, {each:.3} s each", frames.len());
    Ok(())
}

fn main() -> ExitCode {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let result = match args.as_slice() {
        [page, out, frames @ ..] if !frames.is_empty() => frame_list(frames)
            .ok_or_else(|| USAGE.into())
            .and_then(|frames| run(Path::new(page), Path::new(out), &frames)),
        _ => Err(USAGE.into()),
    };
    match result {
        Ok(()) => ExitCode::SUCCESS,
        Err(error) => {
            eprintln!("{error}");
            ExitCode::FAILURE
        }
    }
}
