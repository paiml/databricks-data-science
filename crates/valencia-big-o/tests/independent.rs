//! Cross-checks against sources that share no code with the NOAA module.

use valencia_big_o::solar_ephemeris::{year_2027, SolarDay, VALENCIA_LAT, VALENCIA_LON};

/// Times of the U.S. Naval Observatory for 39.4699 N, 0.3763 W in 2027, as its public
/// service gave them on 1 January 2027. They are quoted here as facts to check against.
/// Source: <https://aa.usno.navy.mil/data/api>, one request a day, with the local offset.
/// Month, day, dawn, sunrise, solar noon, sunset, dusk; rounded to the minute.
const PUBLISHED: [(u32, u32, &str, &str, &str, &str, &str); 30] = [
    (1, 1, "07:52", "08:22", "13:05", "17:48", "18:18"),
    (1, 5, "07:52", "08:22", "13:07", "17:52", "18:22"),
    (1, 7, "07:52", "08:22", "13:08", "17:54", "18:23"),
    (1, 26, "07:45", "08:14", "13:14", "18:14", "18:43"),
    (1, 29, "07:43", "08:12", "13:15", "18:18", "18:46"),
    (2, 15, "07:26", "07:54", "13:16", "18:38", "19:05"),
    (3, 17, "06:44", "07:10", "13:10", "19:10", "19:37"),
    (3, 18, "06:42", "07:09", "13:10", "19:11", "19:38"),
    (3, 27, "06:27", "06:54", "13:07", "19:20", "19:47"),
    (3, 28, "07:26", "07:53", "14:07", "20:21", "20:48"),
    (4, 15, "06:57", "07:25", "14:02", "20:39", "21:07"),
    (5, 4, "06:30", "06:59", "13:58", "20:58", "21:27"),
    (5, 5, "06:29", "06:58", "13:58", "20:59", "21:28"),
    (6, 21, "06:02", "06:35", "14:03", "21:32", "22:05"),
    (6, 28, "06:04", "06:37", "14:05", "21:33", "22:05"),
    (7, 15, "06:15", "06:47", "14:08", "21:28", "21:59"),
    (7, 26, "06:25", "06:56", "14:08", "21:20", "21:51"),
    (8, 15, "06:45", "07:14", "14:06", "20:58", "21:26"),
    (9, 24, "07:24", "07:51", "13:54", "19:56", "20:23"),
    (9, 26, "07:26", "07:53", "13:53", "19:53", "20:19"),
    (9, 27, "07:27", "07:53", "13:53", "19:51", "20:18"),
    (10, 15, "07:44", "08:11", "13:47", "19:23", "19:50"),
    (10, 30, "07:59", "08:27", "13:45", "19:03", "19:31"),
    (10, 31, "07:00", "07:28", "12:45", "18:02", "18:29"),
    (11, 15, "07:16", "07:45", "12:46", "17:47", "18:15"),
    (12, 1, "07:33", "08:02", "12:50", "17:38", "18:08"),
    (12, 7, "07:38", "08:08", "12:53", "17:38", "18:08"),
    (12, 21, "07:48", "08:18", "12:59", "17:41", "18:11"),
    (12, 22, "07:48", "08:18", "13:00", "17:41", "18:12"),
    (12, 31, "07:51", "08:22", "13:04", "17:47", "18:17"),
];

fn secs(text: &str) -> f64 {
    let units = [3600.0, 60.0];
    text.split(':')
        .zip(units)
        .map(|(part, unit)| part.parse::<f64>().unwrap() * unit)
        .sum()
}

#[test]
fn published_table_agrees() {
    let year = year_2027();
    for (month, day, dawn, sunrise, noon, sunset, dusk) in PUBLISHED {
        let d: &SolarDay = year
            .iter()
            .find(|d| (d.date.month, d.date.day) == (month, day))
            .unwrap();
        for (ours, published) in [
            (d.dawn_local_secs, dawn),
            (d.sunrise_local_secs, sunrise),
            (d.noon_local_secs, noon),
            (d.sunset_local_secs, sunset),
            (d.dusk_local_secs, dusk),
        ] {
            // Half a minute of rounding, and 5 s between the two models.
            let apart = ours - secs(published);
            assert!(apart.abs() <= 35.0, "{month}-{day} {published}: {apart}");
        }
    }
}

/// Altitude of the sun in degrees, `days` after J2000.0 (JD 2451545.0 UT).
///
/// The Astronomical Almanac's low-precision sun, turned to the horizon with
/// sidereal time. It uses no equation of time and no hour-angle formula.
fn almanac_altitude(days: f64) -> f64 {
    let mean_long = 280.460 + 0.985_647_4 * days;
    let g = (357.528 + 0.985_600_3 * days).to_radians();
    let long = (mean_long + 1.915 * g.sin() + 0.020 * (2.0 * g).sin()).to_radians();
    let tilt = (23.439 - 0.000_000_4 * days).to_radians();
    let right_ascension = (tilt.cos() * long.sin()).atan2(long.cos());
    let declination = (tilt.sin() * long.sin()).asin();
    let sidereal_deg = 15.0 * (18.697_374_558 + 24.065_709_824_419_08 * days);
    let hour_angle = (sidereal_deg + VALENCIA_LON).to_radians() - right_ascension;
    let lat = VALENCIA_LAT.to_radians();
    (lat.sin() * declination.sin() + lat.cos() * declination.cos() * hour_angle.cos())
        .asin()
        .to_degrees()
}

/// The moment between `low` and `high` at which the sun crosses `altitude`.
fn crossing(mut low: f64, mut high: f64, altitude: f64) -> f64 {
    let low_is_above = almanac_altitude(low) > altitude;
    for _ in 0..50 {
        let middle = (low + high) / 2.0;
        if (almanac_altitude(middle) > altitude) == low_is_above {
            low = middle;
        } else {
            high = middle;
        }
    }
    low
}

#[test]
fn almanac_method_agrees_on_every_day() {
    let year = year_2027();
    for d in &year {
        // 2027-01-01T00:00 UT is 9861.5 days after J2000.0.
        let midnight = 9_861.5 + f64::from(d.day_of_year - 1);
        let local = |t: f64| (t - midnight) * 86_400.0 + d.utc_offset_secs as f64;
        for (ours, from, to, altitude) in [
            (d.sunrise_local_secs, 0.0, 0.5, -0.833),
            (d.sunset_local_secs, 0.5, 1.0, -0.833),
            (d.dawn_local_secs, 0.0, 0.5, -6.0),
            (d.dusk_local_secs, 0.5, 1.0, -6.0),
        ] {
            let other = local(crossing(midnight + from, midnight + to, altitude));
            assert!(
                (ours - other).abs() < 6.0,
                "{:?}: {ours} and {other}",
                d.date
            );
        }
    }
}

/// The dates that the story names, found again with the almanac method.
#[test]
fn almanac_method_finds_the_same_anchor_dates() {
    let daylight = |i: usize| {
        let midnight = 9_861.5 + i as f64;
        86_400.0
            * (crossing(midnight + 0.5, midnight + 1.0, -0.833)
                - crossing(midnight, midnight + 0.5, -0.833))
    };
    let theirs: Vec<f64> = (0..365).map(daylight).collect();
    let ours: Vec<f64> = year_2027().iter().map(|d| d.daylight_secs).collect();
    let shortest = |v: &[f64]| (0..365).min_by(|&a, &b| v[a].total_cmp(&v[b])).unwrap();
    let longest = |v: &[f64]| (0..365).max_by(|&a, &b| v[a].total_cmp(&v[b])).unwrap();
    let crossing_12h = |v: &[f64]| (0..365).find(|&i| v[i] >= 43_200.0).unwrap();
    // Index 355 is 22 December, 171 is 21 June, 76 is 18 March.
    assert_eq!((shortest(&theirs), shortest(&ours)), (355, 355));
    assert_eq!((longest(&theirs), longest(&ours)), (171, 171));
    assert_eq!((crossing_12h(&theirs), crossing_12h(&ours)), (76, 76));
}
