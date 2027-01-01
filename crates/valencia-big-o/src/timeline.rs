//! The clock of the film. Time is the frame number over 60, never a running sum.
//!
//! One table, [`STILLS`], decides everything. In a still moment nothing moves, so
//! a pause in the voice can be made longer there without a new picture. Every cut
//! is the end of a still moment, and every movement is named by the still moments
//! around it: neither can lie inside one.

/// Frames per second.
pub const FPS: u32 = 60;
/// Frames of the film: 180 seconds.
pub const FRAMES: u32 = 10_800;
/// Frames of slowing down before a still moment, and of starting after it.
const RAMP: f64 = 48.0;

/// The still moments in frames: the first one, and the first one after it.
pub const STILLS: [(u32, u32); 20] = [
    (682, 734),
    (873, 926),
    (1148, 1200),
    (1818, 1887),
    (2395, 2464),
    (2631, 2700),
    (3364, 3421),
    (4279, 4336),
    (4742, 4800),
    (5620, 5700),
    (6290, 6342),
    (6693, 6745),
    (7345, 7397),
    (7748, 7800),
    (8418, 8504),
    (9178, 9264),
    (9514, 9600),
    (10153, 10202),
    (10507, 10556),
    (10751, 10800),
];

/// The still moments that end with a new picture. After the others (the second
/// and the last) the picture goes on.
const CUTS: [usize; 18] = [
    0, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18,
];

/// First frame of each act.
pub const ACTS: [u32; 4] = [0, STILLS[5].1, STILLS[9].1, STILLS[16].1];

/// First frame of each picture.
pub fn shots() -> Vec<u32> {
    let cuts = CUTS.iter().map(|&still| STILLS[still].1);
    std::iter::once(0).chain(cuts).collect()
}

/// The time of a frame in seconds.
pub fn seconds(frame: u32) -> f64 {
    f64::from(frame) / f64::from(FPS)
}

/// The act that a frame belongs to, from 0.
pub fn act_at(frame: u32) -> usize {
    ACTS.iter().filter(|&&first| first <= frame).count() - 1
}

/// 0 at 0 and 1 at 1, with level ends.
pub fn ease(x: f64) -> f64 {
    let x = x.clamp(0.0, 1.0);
    x * x * (3.0 - 2.0 * x)
}

/// Speed of all movement at a frame: 0 in a still moment, 1 away from them.
pub fn speed(frame: u32) -> f64 {
    let frame = f64::from(frame);
    STILLS
        .iter()
        .map(|&(start, end)| ease((f64::from(start) - frame).max(frame - f64::from(end)) / RAMP))
        .fold(1.0, f64::min)
}

/// The distance moved up to each frame.
pub struct Motion(Vec<f64>);

impl Motion {
    pub fn new() -> Self {
        let mut moved = 0.0;
        let steps = (1..FRAMES).map(|frame| {
            moved += (speed(frame - 1) + speed(frame)) / 2.0;
            moved
        });
        Self(std::iter::once(0.0).chain(steps).collect())
    }

    /// The distance at a frame; past the end, that of the last frame.
    pub fn at(&self, frame: u32) -> f64 {
        self.0[(frame as usize).min(self.0.len() - 1)]
    }

    /// How far a movement from the end of one still moment to the start of
    /// another has come: 0 to 1, at the speed of the film.
    pub fn progress(&self, after: usize, until: usize, frame: u32) -> f64 {
        self.part(STILLS[after].1, STILLS[until].0, frame)
    }

    /// The same for the first picture: from the first frame to the first still moment.
    pub fn opening(&self, frame: u32) -> f64 {
        self.part(0, STILLS[0].0, frame)
    }

    fn part(&self, start: u32, end: u32, frame: u32) -> f64 {
        let (start, end) = (self.at(start), self.at(end));
        ((self.at(frame) - start) / (end - start)).clamp(0.0, 1.0)
    }
}

impl Default for Motion {
    fn default() -> Self {
        Self::new()
    }
}
