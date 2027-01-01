//! Calendar, clock changes, the ephemeris gates and the shape of the records.

use valencia_big_o::solar_ephemeris::*;

fn date(year: i64, month: u32, day: u32) -> Date {
    Date { year, month, day }
}

fn on(days: &[SolarDay], month: u32, day: u32) -> &SolarDay {
    days.iter()
        .find(|d| (d.date.month, d.date.day) == (month, day))
        .unwrap()
}

fn hm(hours: u32, minutes: u32) -> f64 {
    f64::from(hours * 3600 + minutes * 60)
}

#[test]
fn day_numbers_match_known_dates() {
    assert_eq!(day_number(date(1970, 1, 1)), 0);
    assert_eq!(day_number(date(2000, 1, 1)), 10_957);
    assert_eq!(day_number(date(2027, 1, 1)), 20_819);
    assert_eq!(day_number(date(1969, 12, 31)), -1);
}

#[test]
fn dates_round_trip_over_four_centuries() {
    let first = day_number(date(1900, 1, 1));
    let mut previous = date_of(first - 1);
    assert_eq!(previous, date(1899, 12, 31));
    for number in first..first + 146_097 {
        let current = date_of(number);
        assert_eq!(day_number(current), number);
        let next_day = current.day == previous.day + 1 && current.month == previous.month;
        let next_month = current.day == 1 && previous.day >= 28;
        assert!(next_day || next_month, "{previous:?} then {current:?}");
        previous = current;
    }
    assert_eq!(date_of(day_number(date(2100, 2, 28)) + 1), date(2100, 3, 1));
    assert_eq!(
        date_of(day_number(date(2028, 2, 28)) + 1),
        date(2028, 2, 29)
    );
}

#[test]
fn clocks_change_at_one_utc_on_the_last_sundays() {
    for (year, march, october) in [
        (2026, 29, 25),
        (2027, 28, 31),
        (2028, 26, 29),
        (2024, 31, 27),
    ] {
        let spring = day_number(date(year, 3, march));
        let autumn = day_number(date(year, 10, october));
        assert_eq!(madrid_offset_secs(spring, 59.99), 3600);
        assert_eq!(madrid_offset_secs(spring, 60.0), 7200);
        assert_eq!(madrid_offset_secs(autumn, 59.99), 7200);
        assert_eq!(madrid_offset_secs(autumn, 60.0), 3600);
    }
}

#[test]
fn the_year_has_365_consecutive_days() {
    let year = year_2027();
    assert_eq!(year.len(), 365);
    for (i, day) in year.iter().enumerate() {
        assert_eq!(day.day_of_year as usize, i + 1);
        assert_eq!(day_number(day.date), 20_819 + i as i64);
    }
    assert_eq!(year[364].date, date(2027, 12, 31));
}

#[test]
fn events_come_in_order_and_daylight_is_sunset_minus_sunrise() {
    for d in year_2027() {
        assert!(d.dawn_local_secs < d.sunrise_local_secs);
        assert!(d.sunrise_local_secs < d.noon_local_secs);
        assert!(d.noon_local_secs < d.sunset_local_secs);
        assert!(d.sunset_local_secs < d.dusk_local_secs);
        let wall_clock = d.sunset_local_secs - d.sunrise_local_secs;
        assert!((wall_clock - d.daylight_secs).abs() < 1e-6, "{:?}", d.date);
    }
}

#[test]
fn clock_changes_move_the_wall_clock_but_not_the_daylight() {
    let year = year_2027();
    for (month, day, hour) in [(3, 28, 3600.0), (10, 31, -3600.0)] {
        let after = on(&year, month, day);
        let before = &year[after.day_of_year as usize - 2];
        assert_eq!(
            (after.utc_offset_secs - before.utc_offset_secs) as f64,
            hour
        );
        for (a, b) in [
            (after.dawn_local_secs, before.dawn_local_secs),
            (after.sunrise_local_secs, before.sunrise_local_secs),
            (after.noon_local_secs, before.noon_local_secs),
            (after.sunset_local_secs, before.sunset_local_secs),
            (after.dusk_local_secs, before.dusk_local_secs),
        ] {
            assert!((a - b - hour).abs() < 120.0, "{a} {b}");
        }
        assert!(after.daily_delta_secs.abs() < 157.0);
    }
}

#[test]
fn first_delta_uses_31_december_2026() {
    let eve = daylight_secs(day_number(date(2026, 12, 31)));
    let first = year_2027()[0];
    assert_eq!(first.daily_delta_secs, first.daylight_secs - eve);
    assert!((first.daily_delta_secs - 38.6).abs() < 0.1);
}

#[test]
fn each_delta_is_the_difference_to_the_day_before() {
    for pair in year_2027().windows(2) {
        let change = pair[1].daylight_secs - pair[0].daylight_secs;
        assert_eq!(pair[1].daily_delta_secs, change);
    }
}

#[test]
fn ephemeris_gates_hold() {
    let year = year_2027();
    assert!((on(&year, 12, 7).sunset_local_secs - hm(17, 37)).abs() <= 60.0);
    assert!((on(&year, 12, 21).daylight_secs - hm(9, 23)).abs() <= 60.0);
    assert!((on(&year, 6, 21).daylight_secs - hm(14, 57)).abs() <= 60.0);
    assert!((on(&year, 3, 18).daily_delta_secs - 156.0).abs() <= 2.0);
}

/// Worked values in Meeus, Astronomical Algorithms, examples 25.a and 28.b:
/// 1992 October 13, 0h: declination -7.785 degrees, equation of time +13 m 42.6 s.
#[test]
fn position_matches_meeus_example() {
    let (declination, equation) = sun_position(julian_century(day_number(date(1992, 10, 13)), 0.0));
    assert!((declination + 7.785).abs() < 0.001, "{declination}");
    assert!((equation * 60.0 - 822.6).abs() < 1.0, "{equation}");
}

/// US Naval Observatory: equinoxes 20 March 20:25 and 23 September 06:02,
/// solstices 21 June 14:11 and 22 December 02:42 UT.
#[test]
fn declination_matches_the_2027_seasons() {
    let declination = |month, day, hour: f64, minute: f64| {
        sun_position(julian_century(
            day_number(date(2027, month, day)),
            hour * 60.0 + minute,
        ))
        .0
    };
    // The declination moves 0.016 degrees an hour at an equinox.
    assert!(declination(3, 20, 20.0, 25.0).abs() < 0.002);
    assert!(declination(9, 23, 6.0, 2.0).abs() < 0.002);
    assert!((declination(6, 21, 14.0, 11.0) - 23.437).abs() < 0.002);
    assert!((declination(12, 22, 2.0, 42.0) + 23.437).abs() < 0.002);
}

#[test]
fn records_carry_position_at_solar_noon() {
    let year = year_2027();
    for d in &year {
        // Noon is 12:00 minus four minutes per degree east, minus the equation of time.
        let clock =
            43_200.0 - 240.0 * VALENCIA_LON - d.equation_of_time_secs + d.utc_offset_secs as f64;
        assert!((d.noon_local_secs - clock).abs() < 0.01, "{:?}", d.date);
    }
    assert!((on(&year, 6, 21).declination_deg - 23.437).abs() < 0.002);
}

#[test]
fn polar_days_have_no_sunrise() {
    let summer = day_number(date(2027, 6, 21));
    let winter = day_number(date(2027, 12, 21));
    for day in [summer, winter] {
        assert_eq!(
            event_utc_minutes(80.0, 0.0, day, Event::Rising(ZENITH_SUNRISE)),
            None
        );
        assert_eq!(
            event_utc_minutes(80.0, 0.0, day, Event::Setting(ZENITH_SUNRISE)),
            None
        );
        assert!(event_utc_minutes(80.0, 0.0, day, Event::Noon).is_some());
    }
    assert_eq!(hour_angle(80.0, 23.4, ZENITH_SUNRISE), None);
    assert_eq!(hour_angle(80.0, -23.4, ZENITH_SUNRISE), None);
    assert!(hour_angle(0.0, 0.0, 90.0).is_some_and(|angle| (angle - 90.0).abs() < 1e-9));
}

#[test]
fn multi_year_arrays_extend_the_year() {
    let many = days_from_2027(100_000);
    assert_eq!(many.len(), 100_000);
    assert_eq!(many[..365], year_2027()[..]);
    assert_eq!(many[365].date, date(2028, 1, 1));
    assert_eq!(many[365].day_of_year, 1);
    assert_eq!(many[365 + 365].day_of_year, 366);
    assert_eq!(many[99_999].date, date(2300, 10, 16));
    assert!(many.iter().all(|d| d.daylight_secs.is_finite()));
    assert!(days_from_2027(0).is_empty());
}
