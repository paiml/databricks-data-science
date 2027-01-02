//! Five algorithms over solar records, each with an operation counter.
//!
//! Counters are `u64`, not `usize`: the all-pairs search at n = 100,000 makes
//! 4,999,950,000 comparisons, which overflows the 32-bit `usize` of wasm32.

use std::borrow::Borrow;
use std::hint::black_box;

use crate::solar_ephemeris::{days_from_2027, year_2027, SolarDay};

/// Twelve hours in seconds.
pub const TWELVE_HOURS: f64 = 12.0 * 3600.0;
/// Input sizes of the scaling table.
pub const SIZES: [usize; 5] = [10, 100, 1_000, 10_000, 100_000];

/// Daylight at one point of the spring window.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct DaylightSample {
    /// Days after 1 January 2027; a fraction for interpolated samples.
    pub day: f64,
    pub daylight_secs: f64,
}

/// Samples proven to rise strictly, the precondition of the binary search.
///
/// The proof costs O(n) once, in [`RisingDaylight::new`]. The type then carries
/// it, so the search itself stays O(log n).
#[derive(Clone, Debug, PartialEq)]
pub struct RisingDaylight(Vec<DaylightSample>);

impl RisingDaylight {
    /// Refuses samples that do not rise strictly, with the text of the contract.
    /// A multi-year array fails here: its daylight goes up and down every year.
    pub fn new(samples: Vec<DaylightSample>) -> Result<Self, &'static str> {
        let rising = |pair: &[DaylightSample]| pair[0].daylight_secs < pair[1].daylight_secs;
        if samples.windows(2).all(rising) {
            Ok(Self(samples))
        } else {
            Err(env!("PRE_RISING"))
        }
    }

    pub fn samples(&self) -> &[DaylightSample] {
        &self.0
    }
}

/// The real spring of 2027: every day from 1 January to the longest day.
pub fn spring_days() -> Vec<DaylightSample> {
    let year = year_2027();
    let longest = (1..year.len())
        .find(|&i| year[i].daylight_secs <= year[i - 1].daylight_secs)
        .expect("daylight falls again after the June solstice");
    year[..longest]
        .iter()
        .enumerate()
        .map(|(i, day)| DaylightSample {
            day: i as f64,
            daylight_secs: day.daylight_secs,
        })
        .collect()
}

/// `n` evenly spaced samples of the same spring, interpolated between real days.
///
/// This is how the binary search gets a sorted input of any size. It is
/// synthetic: one spring has fewer than 200 days.
pub fn spring_samples(n: usize) -> Vec<DaylightSample> {
    let days = spring_days();
    let last = days.len() - 1;
    (0..n)
        .map(|i| {
            let day = (i * last) as f64 / n.saturating_sub(1).max(1) as f64;
            let before = (day as usize).min(last - 1);
            let (a, b) = (days[before].daylight_secs, days[before + 1].daylight_secs);
            DaylightSample {
                day,
                daylight_secs: a + (b - a) * (day - before as f64),
            }
        })
        .collect()
}

/// Records that can only be read one at a time, by their place.
///
/// The look-up gets nothing more, so a hidden walk over all of them would show up
/// as reads. Tests count those, also for the plain list that the program uses.
pub trait Records {
    fn get(&self, index: usize) -> Option<&SolarDay>;
}

impl<Day: Borrow<SolarDay>> Records for [Day] {
    fn get(&self, index: usize) -> Option<&SolarDay> {
        <[Day]>::get(self, index).map(Borrow::borrow)
    }
}

/// O(1): sunset of the record at `index` (index 0 is 1 January). One operation: one access.
pub fn lookup_sunset(days: &(impl Records + ?Sized), index: usize, ops: &mut u64) -> Option<f64> {
    *ops += 1;
    days.get(index).map(|day| day.sunset_local_secs)
}

/// O(log n): index of the first sample with at least 12 hours of daylight.
/// One operation: one comparison with the target.
pub fn first_day_above_12h(samples: &RisingDaylight, ops: &mut u64) -> Option<usize> {
    let (mut low, mut high) = (0, samples.0.len());
    while low < high {
        *ops += 1;
        let mid = low + (high - low) / 2;
        if samples.0[mid].daylight_secs < TWELVE_HOURS {
            low = mid + 1;
        } else {
            high = mid;
        }
    }
    (low < samples.0.len()).then_some(low)
}

/// O(n): index of the largest daily gain; the first one wins a tie.
/// One operation: one record visited.
pub fn peak_daily_gain(days: &[SolarDay], ops: &mut u64) -> Option<usize> {
    let mut best = None;
    let mut best_gain = f64::NEG_INFINITY;
    for (i, day) in days.iter().enumerate() {
        *ops += 1;
        if day.daily_delta_secs > best_gain {
            best_gain = day.daily_delta_secs;
            best = Some(i);
        }
    }
    best
}

/// O(n log n): sorts the records by sunset time, in place.
/// One operation: one call of the comparison closure.
///
/// `total_cmp` orders every `f64`, so nothing can panic. The count belongs to
/// the standard library's sort: another compiler release may change it.
pub fn rank_by_sunset(days: &mut [SolarDay], ops: &mut u64) {
    days.sort_unstable_by(|a, b| {
        *ops += 1;
        a.sunset_local_secs.total_cmp(&b.sunset_local_secs)
    });
}

/// O(n^2): the two days whose daylight differs least, and the difference in seconds.
/// One operation: one pair compared. Fewer than two records, or a day without a
/// number, are refused with the text of the contract.
pub fn closest_daylight_pair(
    days: &[SolarDay],
    ops: &mut u64,
) -> Result<(usize, usize, f64), &'static str> {
    if !days.iter().all(|day| day.daylight_secs.is_finite()) {
        return Err(env!("PRE_FINITE"));
    }
    let mut best = None;
    let mut smallest = f64::INFINITY;
    for i in 0..days.len() {
        for j in (i + 1)..days.len() {
            *ops += 1;
            let difference = (days[i].daylight_secs - days[j].daylight_secs).abs();
            if difference < smallest {
                smallest = difference;
                best = Some((i, j, difference));
            }
        }
    }
    best.ok_or(env!("PRE_TWO_RECORDS"))
}

/// Exact number of pairs among `n` records: n(n-1)/2.
pub fn pair_count(n: u64) -> u64 {
    // One of the two is even. Halving it first keeps the product within 64 bits
    // whenever the result fits.
    let before = n.saturating_sub(1);
    if n.is_multiple_of(2) {
        n / 2 * before
    } else {
        before / 2 * n
    }
}

/// The five algorithms in order of growth.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Algorithm {
    Lookup,
    BinarySearch,
    LinearScan,
    Sort,
    AllPairs,
}

impl Algorithm {
    pub const ALL: [Self; 5] = [
        Self::Lookup,
        Self::BinarySearch,
        Self::LinearScan,
        Self::Sort,
        Self::AllPairs,
    ];

    pub fn name(self) -> &'static str {
        match self {
            Self::Lookup => "lookup_sunset",
            Self::BinarySearch => "first_day_above_12h",
            Self::LinearScan => "peak_daily_gain",
            Self::Sort => "rank_by_sunset",
            Self::AllPairs => "closest_daylight_pair",
        }
    }

    pub fn big_o(self) -> &'static str {
        match self {
            Self::Lookup => "O(1)",
            Self::BinarySearch => "O(log n)",
            Self::LinearScan => "O(n)",
            Self::Sort => "O(n log n)",
            Self::AllPairs => "O(n^2)",
        }
    }
}

/// An operation count that says where it comes from.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Count {
    /// The algorithm ran and the counter was read.
    Measured(u64),
    /// The algorithm did not run; the exact formula gave the number.
    Calculated(u64),
}

impl Count {
    pub fn value(self) -> u64 {
        match self {
            Self::Measured(count) | Self::Calculated(count) => count,
        }
    }

    pub fn label(self) -> &'static str {
        match self {
            Self::Measured(_) => "measured",
            Self::Calculated(_) => "calculated",
        }
    }
}

/// Puts records in a fixed pseudo-random order (Fisher-Yates with xorshift64).
///
/// Calendar order would flatter the sort: the sunsets of the first 100 days
/// already rise, and the standard library sorts such a run with n-1 comparisons.
pub fn shuffle(days: &mut [SolarDay]) {
    let mut state: u64 = 2027;
    for i in (1..days.len()).rev() {
        state ^= state << 13;
        state ^= state >> 7;
        state ^= state << 17;
        days.swap(i, (state % (i as u64 + 1)) as usize);
    }
}

/// Inputs of size `n`, built before the clock starts.
pub struct Inputs {
    days: Vec<SolarDay>,
    shuffled: Vec<SolarDay>,
    to_sort: Vec<SolarDay>,
    spring: RisingDaylight,
}

impl Inputs {
    pub fn new(n: usize) -> Self {
        let days = days_from_2027(n);
        let mut shuffled = days.clone();
        shuffle(&mut shuffled);
        Self {
            days,
            to_sort: shuffled.clone(),
            shuffled,
            spring: RisingDaylight::new(spring_samples(n)).expect("spring daylight rises"),
        }
    }

    /// Puts the sort input back in shuffled order. Call before each sort.
    pub fn reset_sort(&mut self) {
        self.to_sort.copy_from_slice(&self.shuffled);
    }

    /// Runs `algorithm` once and returns its operation count.
    pub fn run(&mut self, algorithm: Algorithm) -> u64 {
        let mut ops = 0;
        match algorithm {
            Algorithm::Lookup => {
                black_box(lookup_sunset(
                    self.days.as_slice(),
                    self.days.len() / 2,
                    &mut ops,
                ));
            }
            Algorithm::BinarySearch => {
                black_box(first_day_above_12h(&self.spring, &mut ops));
            }
            Algorithm::LinearScan => {
                black_box(peak_daily_gain(&self.days, &mut ops));
            }
            Algorithm::Sort => rank_by_sunset(&mut self.to_sort, &mut ops),
            Algorithm::AllPairs => {
                let _ = black_box(closest_daylight_pair(&self.days, &mut ops));
            }
        }
        ops
    }
}

/// Operation counts of all five algorithms at size `n`, in the order of [`Algorithm::ALL`].
///
/// Above `all_pairs_limit` the all-pairs search is not run, and its count is
/// labelled calculated.
pub fn operation_counts(n: usize, all_pairs_limit: usize) -> [Count; 5] {
    let mut inputs = Inputs::new(n);
    Algorithm::ALL.map(|algorithm| {
        if algorithm == Algorithm::AllPairs && n > all_pairs_limit {
            Count::Calculated(pair_count(n as u64))
        } else {
            Count::Measured(inputs.run(algorithm))
        }
    })
}
