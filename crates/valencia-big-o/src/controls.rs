//! What the controls of the page do, apart from the page itself.

use std::fmt::Write;

use crate::complexity_bench::{Algorithm, SIZES};
use crate::layout::grouped;
use crate::scenes::RECORDED_COUNTS;
use crate::timeline::{act_at, ACTS, FPS, FRAMES};

const LAST: u32 = FRAMES - 1;
/// The arrow keys jump five seconds.
const JUMP: u32 = 5 * FPS;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Action {
    PlayOrPause,
    Show(u32),
}

/// What a key does while `frame` is shown; `None` leaves the key to the browser.
pub fn key_action(key: &str, shift: bool, frame: u32) -> Option<Action> {
    if key == " " {
        return Some(Action::PlayOrPause);
    }
    let jump = if shift { 1 } else { JUMP };
    target(key, jump, frame).map(Action::Show)
}

/// The frame that a key leads to.
fn target(key: &str, jump: u32, frame: u32) -> Option<u32> {
    match key {
        "ArrowLeft" => Some(frame.saturating_sub(jump)),
        "ArrowRight" => Some((frame + jump).min(LAST)),
        "Home" => Some(0),
        "End" => Some(LAST),
        digit => act_of_key(digit),
    }
}

/// The first frame of the act that a digit names.
fn act_of_key(digit: &str) -> Option<u32> {
    let number: usize = digit.parse().ok()?;
    ACTS.get(number.checked_sub(1)?).copied()
}

/// `1:20`.
pub fn clock(frame: u32) -> String {
    let seconds = frame / FPS;
    format!("{}:{:02}", seconds / 60, seconds % 60)
}

/// The frame to show when the film has played for `millis` from `start`.
pub fn frame_after(start: u32, millis: f64) -> u32 {
    let played = (millis * f64::from(FPS) / 1000.0).round() as u32;
    (start + played).min(LAST)
}

/// Pixels of the picture for a place of `width` on a screen with `ratio` pixels for each.
pub fn picture_size(width: f64, ratio: f64) -> (u32, u32) {
    let width = (width * ratio).round().clamp(320.0, 3840.0);
    (width as u32, (width * 9.0 / 16.0).round() as u32)
}

/// The number of records changes only the act about code.
pub fn size_works(frame: u32) -> bool {
    act_at(frame) == 2
}

/// The counts as text, for a browser that cannot draw.
pub fn counts_table() -> String {
    let mut out = format!("{:<12}", "records");
    for n in SIZES {
        // Writing to a String cannot fail.
        let _ = write!(out, "{:>15}", grouped(n as u64));
    }
    for (i, algorithm) in Algorithm::ALL.into_iter().enumerate() {
        let _ = write!(out, "\n{:<12}", algorithm.big_o());
        for counts in RECORDED_COUNTS {
            let _ = write!(out, "{:>15}", grouped(counts[i]));
        }
    }
    out
}
