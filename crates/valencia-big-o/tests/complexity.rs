//! Results of the five algorithms and growth of their operation counts.

use std::borrow::Borrow;
use std::cell::Cell;
use std::sync::atomic::{AtomicU64, Ordering};
use std::sync::{mpsc, OnceLock};
use std::time::Duration;

use valencia_big_o::complexity_bench::*;
use valencia_big_o::solar_ephemeris::{days_from_2027, year_2027, Date, SolarDay};

fn date(month: u32, day: u32) -> Date {
    Date {
        year: 2027,
        month,
        day,
    }
}

/// Records that differ only in the three values the algorithms read.
fn records(values: &[f64]) -> Vec<SolarDay> {
    let base = days_from_2027(1)[0];
    values
        .iter()
        .map(|&value| SolarDay {
            daylight_secs: value,
            sunset_local_secs: value,
            daily_delta_secs: value,
            ..base
        })
        .collect()
}

fn samples(values: &[f64]) -> Vec<DaylightSample> {
    values
        .iter()
        .map(|&daylight_secs| DaylightSample {
            day: 0.0,
            daylight_secs,
        })
        .collect()
}

#[test]
fn lookup_reads_the_record_at_the_index() {
    let year = year_2027();
    let mut ops = 0;
    assert_eq!(
        lookup_sunset(year.as_slice(), 340, &mut ops),
        Some(year[340].sunset_local_secs)
    );
    assert_eq!(year[340].date, date(12, 7));
    assert_eq!(lookup_sunset(year.as_slice(), 365, &mut ops), None);
    assert_eq!(ops, 2);
}

/// Records that count how often one of them is read.
struct Watched<'a> {
    days: &'a [SolarDay],
    reads: Cell<u64>,
}

impl Records for Watched<'_> {
    fn get(&self, index: usize) -> Option<&SolarDay> {
        self.reads.set(self.reads.get() + 1);
        self.days.get(index)
    }
}

/// The counter says one step; this counts the reads that really happen.
#[test]
fn lookup_reads_one_record_whatever_the_size() {
    for n in [10, 1_000, 100_000] {
        let days = days_from_2027(n);
        let watched = Watched {
            days: &days,
            reads: Cell::new(0),
        };
        let mut ops = 0;
        let found = lookup_sunset(&watched, n - 1, &mut ops);
        assert_eq!(found, Some(days[n - 1].sunset_local_secs));
        assert_eq!((watched.reads.get(), ops), (1, 1), "{n}");
    }
}

/// A record without a size. A list can hold 2^60 of them and take no memory, but
/// a walk over it takes years.
struct Weightless;

static READS: AtomicU64 = AtomicU64::new(0);

impl Borrow<SolarDay> for Weightless {
    fn borrow(&self) -> &SolarDay {
        static DAY: OnceLock<SolarDay> = OnceLock::new();
        READS.fetch_add(1, Ordering::Relaxed);
        DAY.get_or_init(|| days_from_2027(1)[0])
    }
}

/// The list that the program itself uses also goes straight to its place.
#[test]
fn a_real_list_is_not_walked_either() {
    let (done, answer) = mpsc::channel();
    std::thread::spawn(move || {
        static ENDLESS: [Weightless; 1 << 60] = [const { Weightless }; 1 << 60];
        let found = lookup_sunset(&ENDLESS[..], ENDLESS.len() - 1, &mut 0);
        // Nobody listens any more when this comes too late.
        let _ = done.send(found);
    });
    let found = answer.recv_timeout(Duration::from_secs(20));
    let sunset = days_from_2027(1)[0].sunset_local_secs;
    assert_eq!(
        found.expect("the look-up walks over the list"),
        Some(sunset)
    );
    assert_eq!(READS.load(Ordering::Relaxed), 1);
}

#[test]
fn only_strictly_rising_samples_are_accepted() {
    assert!(RisingDaylight::new(samples(&[1.0, 2.0, 3.0])).is_ok());
    assert!(RisingDaylight::new(samples(&[1.0, 2.0, 2.0])).is_err());
    assert!(RisingDaylight::new(samples(&[1.0, 3.0, 2.0])).is_err());
    assert!(RisingDaylight::new(samples(&[1.0, f64::NAN])).is_err());
    let two_years: Vec<f64> = days_from_2027(730)
        .iter()
        .map(|d| d.daylight_secs)
        .collect();
    assert!(RisingDaylight::new(samples(&two_years)).is_err());
}

#[test]
fn spring_runs_from_new_year_to_the_longest_day() {
    let spring = spring_days();
    assert_eq!(spring.len(), 172);
    let year = year_2027();
    assert_eq!(year[171].date, date(6, 21));
    assert_eq!(spring[171].daylight_secs, year[171].daylight_secs);
    assert_eq!(spring[76].day, 76.0);
}

#[test]
fn spring_samples_keep_the_ends_and_interpolate() {
    let days = spring_days();
    assert_eq!(spring_samples(172), days);
    for n in [2, 10, 100_000] {
        let many = spring_samples(n);
        assert_eq!(many.len(), n);
        assert_eq!(many[0], days[0]);
        assert_eq!(many[n - 1], days[171]);
    }
    let halves = spring_samples(343);
    let middle = (days[0].daylight_secs + days[1].daylight_secs) / 2.0;
    assert!((halves[1].daylight_secs - middle).abs() < 1e-6);
    assert_eq!(spring_samples(1), days[..1]);
    assert!(spring_samples(0).is_empty());
}

#[test]
fn binary_search_finds_18_march() {
    let spring = RisingDaylight::new(spring_days()).unwrap();
    let mut ops = 0;
    let found = first_day_above_12h(&spring, &mut ops).unwrap();
    assert_eq!(year_2027()[found].date, date(3, 18));
    assert!(ops == 7 || ops == 8, "{ops}");
}

#[test]
fn binary_search_agrees_with_a_scan_for_every_target_position() {
    for n in 0..40_usize {
        for boundary in 0..=n {
            let values: Vec<f64> = (0..n)
                .map(|i| TWELVE_HOURS + i as f64 - boundary as f64)
                .collect();
            let rising = RisingDaylight::new(samples(&values)).unwrap();
            let mut ops = 0;
            let expected = (boundary < n).then_some(boundary);
            assert_eq!(first_day_above_12h(&rising, &mut ops), expected);
            // floor(log2 n) + 1 comparisons at most.
            assert!(ops <= u64::from(usize::BITS - n.leading_zeros()));
        }
    }
}

#[test]
fn binary_search_needs_at_most_17_comparisons_at_100_000() {
    let n = 100_000;
    let mut most = 0;
    for boundary in (0..=n).step_by(1_000) {
        let values: Vec<f64> = (0..n)
            .map(|i| TWELVE_HOURS + i as f64 - boundary as f64)
            .collect();
        let rising = RisingDaylight::new(samples(&values)).unwrap();
        let mut ops = 0;
        first_day_above_12h(&rising, &mut ops);
        most = most.max(ops);
    }
    assert_eq!(most, 17);
}

#[test]
fn scan_finds_the_first_largest_gain() {
    let mut ops = 0;
    assert_eq!(
        peak_daily_gain(&records(&[1.0, 5.0, 5.0, 2.0]), &mut ops),
        Some(1)
    );
    assert_eq!(ops, 4);
    assert_eq!(peak_daily_gain(&records(&[-3.0, -2.0]), &mut ops), Some(1));
    assert_eq!(peak_daily_gain(&[], &mut ops), None);
}

/// 18 and 19 March are 0.011 s apart: a tie for any practical purpose.
#[test]
fn peak_gain_of_2027_is_19_march() {
    let year = year_2027();
    let mut ops = 0;
    let peak = peak_daily_gain(&year, &mut ops).unwrap();
    assert_eq!(year[peak].date, date(3, 19));
    assert!(year[peak].daily_delta_secs - year[peak - 1].daily_delta_secs < 0.02);
}

#[test]
fn sort_orders_by_sunset_and_survives_nan() {
    let mut days = year_2027();
    let mut ops = 0;
    rank_by_sunset(&mut days, &mut ops);
    assert!(days
        .windows(2)
        .all(|p| p[0].sunset_local_secs <= p[1].sunset_local_secs));
    assert_eq!(days[0].date, date(12, 7));
    assert_eq!(days[364].date, date(6, 28));

    let mut odd = records(&[3.0, f64::NAN, 1.0, 2.0]);
    rank_by_sunset(&mut odd, &mut ops);
    let sorted: Vec<f64> = odd.iter().map(|d| d.sunset_local_secs).collect();
    assert_eq!(sorted[..3], [1.0, 2.0, 3.0]);
    assert!(sorted[3].is_nan());
}

/// Why the sort gets shuffled records with distinct keys.
#[test]
fn sorted_or_equal_keys_are_not_n_log_n() {
    let mut ops = 0;
    rank_by_sunset(&mut records(&[64_000.0; 1_000]), &mut ops);
    assert_eq!(ops, 999);
    ops = 0;
    rank_by_sunset(&mut days_from_2027(100), &mut ops);
    assert_eq!(ops, 99);
}

#[test]
fn shuffle_is_a_fixed_permutation_of_distinct_sunsets() {
    let original = days_from_2027(100_000);
    let (mut a, mut b) = (original.clone(), original.clone());
    shuffle(&mut a);
    shuffle(&mut b);
    assert_eq!(a, b);
    let moved = a.iter().zip(&original).filter(|(x, y)| x != y).count();
    assert!(moved > 99_900, "{moved}");
    rank_by_sunset(&mut a, &mut 0);
    assert!(a
        .windows(2)
        .all(|p| p[0].sunset_local_secs < p[1].sunset_local_secs));
    a.sort_by_key(|d| (d.date.year, d.day_of_year));
    assert_eq!(a, original);
}

#[test]
fn all_pairs_finds_the_closest_two() {
    let mut ops = 0;
    let found = closest_daylight_pair(&records(&[10.0, 50.0, 90.0, 53.0]), &mut ops);
    assert_eq!(found, Ok((1, 3, 3.0)));
    assert_eq!(ops, 6);
    assert!(closest_daylight_pair(&records(&[1.0]), &mut ops).is_err());
    assert!(closest_daylight_pair(&[], &mut ops).is_err());
}

#[test]
fn closest_pair_of_2027_is_the_december_solstice() {
    let year = year_2027();
    let (i, j, gap) = closest_daylight_pair(&year, &mut 0).unwrap();
    assert_eq!((year[i].date, year[j].date), (date(12, 21), date(12, 22)));
    assert!((gap - 0.41).abs() < 0.01);
}

#[test]
fn pair_count_is_exact_and_does_not_fit_32_bits() {
    assert_eq!([0, 1, 2, 10].map(pair_count), [0, 0, 1, 45]);
    assert_eq!(pair_count(100_000), 4_999_950_000);
    assert!(u32::try_from(pair_count(100_000)).is_err());
    for n in [2, 10, 365] {
        let mut ops = 0;
        closest_daylight_pair(&days_from_2027(n), &mut ops).unwrap();
        assert_eq!(ops, pair_count(n as u64));
    }
}

#[test]
fn names_and_classes_are_distinct() {
    let names = Algorithm::ALL.map(|a| (a.name(), a.big_o()));
    assert_eq!(
        names,
        [
            ("lookup_sunset", "O(1)"),
            ("first_day_above_12h", "O(log n)"),
            ("peak_daily_gain", "O(n)"),
            ("rank_by_sunset", "O(n log n)"),
            ("closest_daylight_pair", "O(n^2)"),
        ]
    );
}

#[test]
fn a_count_above_the_limit_is_labelled_calculated() {
    let at = operation_counts(100, 100)[4];
    let above = operation_counts(100, 99)[4];
    assert_eq!((at, at.label()), (Count::Measured(4950), "measured"));
    assert_eq!(
        (above, above.label()),
        (Count::Calculated(4950), "calculated")
    );
    assert_eq!(at.value(), above.value());
    let others = operation_counts(100, 99);
    assert!(others[..4].iter().all(|count| count.label() == "measured"));
}

#[test]
fn a_repeated_sort_counts_the_same_after_a_reset() {
    let mut inputs = Inputs::new(1_000);
    let first = inputs.run(Algorithm::Sort);
    assert_eq!(inputs.run(Algorithm::Sort), 999);
    inputs.reset_sort();
    assert_eq!(inputs.run(Algorithm::Sort), first);
}

/// The growth gates, with every count measured, all-pairs at 100,000 included.
#[test]
fn counts_grow_as_their_classes_say() {
    let counts = SIZES.map(|n| operation_counts(n, 100_000).map(Count::value));
    for (i, pair) in counts.windows(2).enumerate() {
        let [constant, logarithmic, linear, sort, pairs] =
            std::array::from_fn(|k| pair[1][k] as f64 / pair[0][k] as f64);
        assert_eq!(constant, 1.0);
        assert!(logarithmic < 2.0);
        assert!((2..=4).contains(&(pair[1][1] - pair[0][1])));
        assert_eq!(linear, 10.0);
        // These bands hold from n = 1,000 up. Below that, lower-order
        // terms count: n(n-1)/2 alone gives 110 from 10 to 100.
        if i >= 2 {
            // Above 11.5, so that a linear sort (10) fails.
            assert!((11.5..15.5).contains(&sort), "{sort}");
            assert!((pairs - 100.0).abs() < 5.0, "{pairs}");
        }
    }
    // Four decades of binary search: log2(10) = 3.32 more comparisons per decade.
    let per_decade = (counts[4][1] - counts[0][1]) as f64 / 4.0;
    assert!((per_decade - 3.32).abs() < 0.25, "{per_decade}");
    // The sort stays close to n log2 n.
    for (n, row) in SIZES.into_iter().zip(counts).skip(1) {
        let ratio = row[3] as f64 / (n as f64 * (n as f64).log2());
        assert!((0.9..1.1).contains(&ratio), "{n}: {ratio}");
    }
}

/// n (n - 1) no longer fits into 64 bits here, but half of it does.
#[test]
fn pair_count_is_exact_as_long_as_the_result_fits() {
    assert_eq!(pair_count(4_294_967_297), 9_223_372_039_002_259_456);
    assert_eq!(pair_count(4_294_967_298), 9_223_372_043_297_226_753);
    for (n, pairs) in [(0, 0), (1, 0), (2, 1), (3, 3), (380, 72_010)] {
        assert_eq!(pair_count(n), pairs, "{n}");
    }
}
