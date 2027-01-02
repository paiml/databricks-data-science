//! Text tables and JSON with fixed rounding: the same bytes on every run.
//! No wall-clock time appears here; times live in a separate benchmark file.

use std::fmt::Write;

use crate::complexity_bench::{
    closest_daylight_pair, first_day_above_12h, operation_counts, pair_count, peak_daily_gain,
    spring_days, Algorithm, Count, RisingDaylight, SIZES,
};
use crate::solar_ephemeris::{days_from_2027, year_2027, Date, SolarDay};

/// `value` with `decimals` digits, never as a negative zero.
pub fn fixed(value: f64, decimals: usize) -> String {
    let text = format!("{value:.decimals$}");
    match text.strip_prefix('-') {
        Some(digits) if digits.chars().all(|c| c == '0' || c == '.') => digits.to_string(),
        _ => text,
    }
}

/// `HH:MM:SS`, rounded to the nearest second.
pub fn clock(secs: f64) -> String {
    let s = secs.round() as i64;
    format!("{:02}:{:02}:{:02}", s / 3600, s / 60 % 60, s % 60)
}

/// `YYYY-MM-DD`.
pub fn iso(date: Date) -> String {
    format!("{:04}-{:02}-{:02}", date.year, date.month, date.day)
}

/// The 365 days of 2027 as a table.
pub fn year_table() -> String {
    let mut out = String::from(
        "date        dawn      sunrise   noon      sunset    dusk      daylight  s/day\n",
    );
    for d in year_2027() {
        let _ = writeln!(
            out,
            "{}  {}  {}  {}  {}  {}  {}  {:>7}",
            iso(d.date),
            clock(d.dawn_local_secs),
            clock(d.sunrise_local_secs),
            clock(d.noon_local_secs),
            clock(d.sunset_local_secs),
            clock(d.dusk_local_secs),
            clock(d.daylight_secs),
            fixed(d.daily_delta_secs, 2),
        );
    }
    out
}

/// Counts of every size in [`SIZES`]: one row per size, one column per algorithm.
fn all_counts(all_pairs_limit: usize) -> Vec<(usize, [Count; 5])> {
    SIZES
        .iter()
        .map(|&n| (n, operation_counts(n, all_pairs_limit)))
        .collect()
}

/// Operation counts as a table; calculated counts carry their label.
pub fn scaling_table(all_pairs_limit: usize) -> String {
    let mut out = format!("{:<22}{:<12}", "algorithm", "class");
    for n in SIZES {
        let _ = write!(out, "{n:>14}");
    }
    out.push('\n');
    let counts = all_counts(all_pairs_limit);
    for (i, algorithm) in Algorithm::ALL.into_iter().enumerate() {
        let _ = write!(out, "{:<22}{:<12}", algorithm.name(), algorithm.big_o());
        for (_, row) in &counts {
            let _ = write!(out, "{:>14}", row[i].value());
        }
        let calculated: Vec<String> = counts
            .iter()
            .filter(|(_, row)| row[i].label() == "calculated")
            .map(|(n, _)| n.to_string())
            .collect();
        if !calculated.is_empty() {
            let _ = write!(
                out,
                "  (calculated, not run: n = {})",
                calculated.join(", ")
            );
        }
        out.push('\n');
    }
    out
}

fn day_json(d: &SolarDay) -> String {
    format!(
        "{{\"date\":\"{}\",\"day_of_year\":{},\"dawn_s\":{},\"sunrise_s\":{},\"noon_s\":{},\
         \"sunset_s\":{},\"dusk_s\":{},\"daylight_s\":{},\"delta_s\":{},\"declination_deg\":{},\
         \"equation_of_time_s\":{},\"utc_offset_s\":{}}}",
        iso(d.date),
        d.day_of_year,
        fixed(d.dawn_local_secs, 1),
        fixed(d.sunrise_local_secs, 1),
        fixed(d.noon_local_secs, 1),
        fixed(d.sunset_local_secs, 1),
        fixed(d.dusk_local_secs, 1),
        fixed(d.daylight_secs, 1),
        fixed(d.daily_delta_secs, 2),
        fixed(d.declination_deg, 3),
        fixed(d.equation_of_time_secs, 1),
        d.utc_offset_secs,
    )
}

/// The data file for the video: the year and the operation counts.
pub fn data_json(all_pairs_limit: usize) -> String {
    let days: Vec<String> = year_2027()
        .iter()
        .map(|d| format!("    {}", day_json(d)))
        .collect();
    let mut rows = Vec::new();
    for (n, counts) in all_counts(all_pairs_limit) {
        for (algorithm, count) in Algorithm::ALL.into_iter().zip(counts) {
            rows.push(format!(
                "    {{\"algorithm\":\"{}\",\"class\":\"{}\",\"n\":{n},\"operations\":{},\"source\":\"{}\"}}",
                algorithm.name(),
                algorithm.big_o(),
                count.value(),
                count.label(),
            ));
        }
    }
    format!(
        "{{\n  \"place\": \"Valencia, Spain\",\n  \"latitude_deg\": 39.4699,\n  \
         \"longitude_deg\": -0.3763,\n  \"delta_s\": \"daylight of the day minus daylight of the day before\",\n  \
         \"days\": [\n{}\n  ],\n  \"scaling\": [\n{}\n  ]\n}}\n",
        days.join(",\n"),
        rows.join(",\n"),
    )
}

/// The day with the largest `key`; the first one wins a tie.
fn largest(days: &[SolarDay], key: impl Fn(&SolarDay) -> f64) -> &SolarDay {
    days.iter()
        .reduce(|best, d| if key(d) > key(best) { d } else { best })
        .expect("at least one day")
}

/// The key dates and values of the year, computed from the records.
pub fn facts() -> String {
    // Past the year: 31 December needs the day after it, the December test 20 days more.
    let days = days_from_2027(400);
    let year = &days[..365];
    let forward = |d: &SolarDay| days[d.day_of_year as usize].daily_delta_secs;
    let mut out = String::new();
    let mut line = |name: &str, d: &SolarDay| {
        let _ = writeln!(
            out,
            "{name:<22}{}  rise {}  noon {}  set {}  daylight {} ({} s)  delta {}  forward {}  eot {}  eot change {}",
            iso(d.date),
            clock(d.sunrise_local_secs),
            clock(d.noon_local_secs),
            clock(d.sunset_local_secs),
            clock(d.daylight_secs),
            fixed(d.daylight_secs, 2),
            fixed(d.daily_delta_secs, 3),
            fixed(forward(d), 3),
            fixed(d.equation_of_time_secs, 1),
            fixed(
                days[d.day_of_year as usize].equation_of_time_secs - d.equation_of_time_secs,
                1
            ),
        );
    };
    line("shortest day", largest(year, |d| -d.daylight_secs));
    line("longest day", largest(year, |d| d.daylight_secs));
    line("earliest sunset", largest(year, |d| -d.sunset_local_secs));
    line("latest sunset", largest(year, |d| d.sunset_local_secs));
    line("latest sunrise", largest(year, |d| d.sunrise_local_secs));
    line("latest solar noon", largest(year, |d| d.noon_local_secs));
    line("largest gain", largest(year, |d| d.daily_delta_secs));
    line("largest loss", largest(year, |d| -d.daily_delta_secs));
    line("largest gain forward", largest(year, forward));
    line("largest loss forward", largest(year, |d| -forward(d)));
    for (month, day) in [
        (1, 1),
        (1, 5),
        (1, 7),
        (1, 26),
        (1, 29),
        (3, 18),
        (3, 27),
        (3, 28),
        (5, 5),
        (6, 21),
        (6, 28),
        (9, 24),
        (10, 30),
        (10, 31),
        (12, 7),
        (12, 21),
        (12, 22),
    ] {
        let d = year
            .iter()
            .find(|d| (d.date.month, d.date.day) == (month, day))
            .expect("the date is in 2027");
        line("date", d);
    }
    for month in 1..=12 {
        let in_month: Vec<&SolarDay> = year.iter().filter(|d| d.date.month == month).collect();
        let (first, last) = (in_month[0], in_month[in_month.len() - 1]);
        let _ = writeln!(
            out,
            "month {month:>2}  delta {} to {}  forward {} to {}  first to last day {} min",
            fixed(first.daily_delta_secs, 1),
            fixed(last.daily_delta_secs, 1),
            fixed(forward(first), 1),
            fixed(forward(last), 1),
            fixed((last.daylight_secs - first.daylight_secs) / 60.0, 1),
        );
    }
    out.push_str(&doubling(&days));
    let spring = RisingDaylight::new(spring_days()).expect("spring daylight rises");
    let mut steps = 0;
    first_day_above_12h(&spring, &mut steps);
    let _ = writeln!(
        out,
        "first_day_above_12h on the {} real spring days: {steps} comparisons",
        spring.samples().len(),
    );
    for matches in [380, 25_979] {
        let _ = writeln!(
            out,
            "{matches} matches: {} pairs (calculated)",
            pair_count(matches)
        );
    }
    let mut ops = 0;
    let peak = peak_daily_gain(year, &mut ops).expect("365 days");
    let (i, j, gap) = closest_daylight_pair(year, &mut ops).expect("365 days");
    let _ = writeln!(
        out,
        "peak_daily_gain returns {}; closest_daylight_pair returns {} and {}, {} s apart",
        iso(year[peak].date),
        iso(year[i].date),
        iso(year[j].date),
        fixed(gap, 3),
    );
    out
}

/// The doubling test: daylight gained 10 and 20 days after a start day.
///
/// Twice the days give 4 times the gain for n^2, 2 times for n. From n = 10 to
/// n = 20, n log n gives 2.60 and log n gives 1.30.
fn doubling(days: &[SolarDay]) -> String {
    let mut out = String::new();
    for (name, month, day) in [
        ("from the shortest day", 12, 22),
        ("from 1 February", 2, 1),
        ("from 8 March", 3, 8),
        ("from 1 May", 5, 1),
    ] {
        let start = days
            .iter()
            .position(|d| (d.date.month, d.date.day) == (month, day))
            .expect("the date is in 2027");
        let gain = |later: usize| days[start + later].daylight_secs - days[start].daylight_secs;
        let _ = writeln!(
            out,
            "doubling {name}: 10 days {} min, 20 days {} min, ratio {}",
            fixed(gain(10) / 60.0, 2),
            fixed(gain(20) / 60.0, 2),
            fixed(gain(20) / gain(10), 2),
        );
    }
    out
}
