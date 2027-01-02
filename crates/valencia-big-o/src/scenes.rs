//! The 19 pictures of the film. Each is a function of the frame number and of the
//! number of records that the slider of the page names; the film uses 100,000.

mod code;
mod matches;
mod shapes;
mod year;

use glam::Vec3;

pub use code::{search_path, EXCERPTS};
pub use shapes::gains;
pub use year::HOUR;

use crate::complexity_bench::{shuffle, SIZES};
use crate::layout::{Align, Label, Scene, Solid, View, MARGIN_X, WIDTH};
use crate::solar_ephemeris::{days_from_2027, SolarDay};
use crate::timeline::{ease, shots, Motion};

/// Columns shown of the records that are sorted.
pub const SHOWN: usize = 24;

/// Operation counts at n = 10 to 100,000, in the order of the five algorithms.
/// A test measures them again. The page cannot: five billion steps take too long.
pub const RECORDED_COUNTS: [[u64; 5]; 5] = [
    [1, 4, 10, 25, 45],
    [1, 6, 100, 652, 4_950],
    [1, 10, 1_000, 10_240, 499_500],
    [1, 14, 10_000, 137_799, 49_995_000],
    [1, 17, 100_000, 1_724_663, 4_999_950_000],
];

/// Vertical middle of a title, and of the names under the solids.
const TITLE_Y: f32 = 102.0;
const FLOOR_Y: f32 = 990.0;

/// The data and the clock of the film.
pub struct Film {
    motion: Motion,
    shots: Vec<u32>,
    /// 2027 and the first days of 2028.
    days: Vec<SolarDay>,
    size: usize,
    /// Sunset of the shown records in random order, and the place of each once sorted.
    bars: Vec<(f32, usize)>,
    /// What each step of the search throws away, as parts of the whole.
    cuts: Vec<(f32, f32)>,
}

impl Film {
    /// `size` is a place in [`SIZES`].
    pub fn new(size: usize) -> Self {
        let n = SIZES[size];
        let mut records = days_from_2027(n);
        shuffle(&mut records);
        records.truncate(SHOWN);
        let sunset = |day: &SolarDay| day.sunset_local_secs;
        let place = |day: &SolarDay| records.iter().filter(|d| sunset(d) < sunset(day)).count();
        let (cuts, _) = search_path(n);
        let part = |at: usize| at as f32 / n as f32;
        Self {
            motion: Motion::default(),
            shots: shots(),
            days: days_from_2027(365 + 20),
            size,
            bars: records
                .iter()
                .map(|day| (sunset(day) as f32 / 3600.0, place(day)))
                .collect(),
            cuts: cuts.iter().map(|&(a, b)| (part(a), part(b))).collect(),
        }
    }

    /// The picture of a frame.
    pub fn scene(&self, frame: u32) -> Scene {
        let shot = self.shots.partition_point(|&first| first <= frame);
        let p = self.come(shot, frame);
        match shot {
            2..=6 => self.year_scene(shot, p),
            7..=9 => self.shape_scene(shot, p),
            10..=12 => self.search_scene(shot, p),
            13..=16 => self.work_scene(shot, p),
            _ => match_scene(shot, p),
        }
    }

    /// How far the movement of a shot has come. Most shots end in one still
    /// moment; the single days stop once on their way.
    fn come(&self, shot: usize, frame: u32) -> f32 {
        let come = match shot {
            0..=1 => self.motion.opening(frame),
            2 => self.motion.progress(0, 2, frame),
            _ => self.motion.progress(shot - 1, shot, frame),
        };
        come as f32
    }

    fn year_scene(&self, shot: usize, p: f32) -> Scene {
        let year = &self.days[..365];
        match shot {
            2 => year::single_days(year, p),
            3 => year::whole(year, p),
            4 => year::clock_changes(year, p),
            5 => year::night_falls(year, p),
            _ => shapes::warning(year, p),
        }
    }

    fn shape_scene(&self, shot: usize, p: f32) -> Scene {
        match shot {
            7 => shapes::after_shortest_day(p),
            8 => shapes::in_march(p),
            _ => shapes::limit(&self.days[..365], p),
        }
    }

    fn search_scene(&self, shot: usize, p: f32) -> Scene {
        let counts = &RECORDED_COUNTS[self.size];
        match shot {
            10 => code::records(p),
            11 => code::look_up(counts, p),
            _ => code::search(counts, &self.cuts, p),
        }
    }

    fn work_scene(&self, shot: usize, p: f32) -> Scene {
        let counts = &RECORDED_COUNTS[self.size];
        match shot {
            13 => code::scan(counts, p),
            14 => code::sort(counts, &self.bars, p),
            15 => code::pairs(p),
            _ => code::pair_tower(counts, p),
        }
    }
}

/// The pictures of the matches, at the start and at the end of the film.
fn match_scene(shot: usize, p: f32) -> Scene {
    match shot {
        0..=1 => matches::seasons(p),
        17 => matches::read_once(p),
        18 => matches::pairs(p),
        _ => code::five_growths(p),
    }
}

/// The part of a movement between `from` and `to`, with a soft start and end.
fn phase(p: f32, from: f32, to: f32) -> f32 {
    ease(f64::from((p - from) / (to - from))) as f32
}

/// The camera of all pictures: 40 away, turned a little around the picture.
/// At the distance of the front faces one unit is about 50 pixels, and the
/// ground is at pixel 923.
fn stage(turn: f32) -> View {
    let (sin, cos) = turn.to_radians().sin_cos();
    let target = Vec3::new(0.0, 7.6, 0.0);
    View {
        eye: target + Vec3::new(sin * 40.0, 3.0, cos * 40.0),
        target,
        angle: 30.0,
    }
}

/// A scene with its title at the top left.
fn titled(view: View, title: &str) -> Scene {
    Scene {
        view,
        solids: Vec::new(),
        labels: vec![Label::new(title, 72.0, MARGIN_X, TITLE_Y, Align::Left)],
    }
}

/// The Big-O name at the top right.
fn big_o(name: &str) -> Label {
    Label::new(name, 80.0, WIDTH - MARGIN_X, TITLE_Y, Align::Right)
}

/// Lines of code below the title.
fn code_lines(code: &str, x: f32, y: f32) -> Vec<Label> {
    let name = Label::new("Rust", 42.0, x, y, Align::Left);
    let line = |(i, line)| Label::code(line, 42.0, x, y + 64.0 + 57.0 * i as f32);
    [name]
        .into_iter()
        .chain(code.lines().enumerate().map(line))
        .collect()
}

/// A number with its unit below it.
fn amount(number: &str, unit: &str, x: f32, y: f32, align: Align) -> [Label; 2] {
    [
        Label::new(number, 104.0, x, y, align),
        Label::new(unit, 48.0, x, y + 96.0, align),
    ]
}

/// A name under a solid that stands on the ground.
fn under(view: &View, solid: &Solid, name: &str, px: f32) -> Label {
    let [left, _, right, _] = view.bounds(solid);
    Label::new(name, px, (left + right) / 2.0, FLOOR_Y, Align::Middle)
}
