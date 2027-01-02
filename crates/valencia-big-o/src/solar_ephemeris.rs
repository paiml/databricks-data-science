//! NOAA solar calculation (Julian century form, after Meeus) for Valencia, Spain.
//!
//! What "sunrise of a day" means here: the event is solved in UTC for the civil
//! date, then shown with the UTC offset in force *at that instant*. Both clock
//! changes happen at 01:00 UTC, before civil dawn, so on a change day every
//! event already carries the new offset. Daylight is the difference of two UTC
//! instants, so a clock change never alters it.

/// Degrees north.
pub const VALENCIA_LAT: f64 = 39.4699;
/// Degrees east (negative is west).
pub const VALENCIA_LON: f64 = -0.3763;
/// Zenith angle of sunrise and sunset: refraction plus the solar radius.
pub const ZENITH_SUNRISE: f64 = 90.833;
/// Zenith angle of civil twilight.
pub const ZENITH_CIVIL: f64 = 96.0;
/// The project year.
pub const YEAR: i64 = 2027;

const MINUTES_PER_DAY: f64 = 1440.0;
/// NOAA's calculator solves each event twice; the later passes change it by less than 0.01 s.
const PASSES: usize = 4;

/// A date in the proleptic Gregorian calendar.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Date {
    pub year: i64,
    pub month: u32,
    pub day: u32,
}

/// One civil day at Valencia. Local times are seconds after 00:00 on the wall clock.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct SolarDay {
    pub date: Date,
    /// 1..=365, or 366 in a leap year.
    pub day_of_year: u32,
    pub dawn_local_secs: f64,
    pub sunrise_local_secs: f64,
    pub noon_local_secs: f64,
    pub sunset_local_secs: f64,
    pub dusk_local_secs: f64,
    /// Sunset minus sunrise, both in UTC.
    pub daylight_secs: f64,
    /// Daylight of this day minus daylight of the day before.
    pub daily_delta_secs: f64,
    /// Solar declination at solar noon, degrees.
    pub declination_deg: f64,
    /// Equation of time at solar noon, seconds (positive: the sun is ahead of the clock).
    pub equation_of_time_secs: f64,
    /// UTC offset in force at sunrise, seconds.
    pub utc_offset_secs: i64,
}

/// Days since 1970-01-01.
pub fn day_number(date: Date) -> i64 {
    let y = if date.month <= 2 {
        date.year - 1
    } else {
        date.year
    };
    let era = y.div_euclid(400);
    let year_of_era = y.rem_euclid(400);
    let shifted_month = (i64::from(date.month) + 9) % 12;
    let day_of_year = (153 * shifted_month + 2) / 5 + i64::from(date.day) - 1;
    let day_of_era = year_of_era * 365 + year_of_era / 4 - year_of_era / 100 + day_of_year;
    era * 146_097 + day_of_era - 719_468
}

/// Inverse of [`day_number`].
pub fn date_of(day_number: i64) -> Date {
    let z = day_number + 719_468;
    let era = z.div_euclid(146_097);
    let day_of_era = z.rem_euclid(146_097);
    let year_of_era =
        (day_of_era - day_of_era / 1460 + day_of_era / 36_524 - day_of_era / 146_096) / 365;
    let day_of_year = day_of_era - (365 * year_of_era + year_of_era / 4 - year_of_era / 100);
    let shifted_month = (5 * day_of_year + 2) / 153;
    let day = (day_of_year - (153 * shifted_month + 2) / 5 + 1) as u32;
    let month = ((shifted_month + 2) % 12 + 1) as u32;
    let year = year_of_era + era * 400 + i64::from(month <= 2);
    Date { year, month, day }
}

/// Day number of the last Sunday of a 31-day month (March and October).
fn last_sunday(year: i64, month: u32) -> i64 {
    let last = day_number(Date {
        year,
        month,
        day: 31,
    });
    // 1970-01-01 was a Thursday, so day number 3 was a Sunday.
    last - (last - 3).rem_euclid(7)
}

/// UTC offset of Europe/Madrid in seconds at `utc_minutes` after 00:00 UTC of `day`.
///
/// The EU rule: summer time from 01:00 UTC on the last Sunday of March to
/// 01:00 UTC on the last Sunday of October. Years after 2027 assume that the
/// rule stays in force.
pub fn madrid_offset_secs(day: i64, utc_minutes: f64) -> i64 {
    let year = date_of(day).year;
    let instant = day as f64 * MINUTES_PER_DAY + utc_minutes;
    let change = |month| last_sunday(year, month) as f64 * MINUTES_PER_DAY + 60.0;
    if instant >= change(3) && instant < change(10) {
        7200
    } else {
        3600
    }
}

/// Solar declination (degrees) and equation of time (minutes) at `t` Julian
/// centuries after J2000.0. These are the formulas of NOAA's solar calculator.
pub fn sun_position(t: f64) -> (f64, f64) {
    let mean_long = (280.46646 + t * (36_000.769_83 + t * 0.000_303_2))
        .rem_euclid(360.0)
        .to_radians();
    let anomaly = (357.52911 + t * (35_999.050_29 - 0.000_153_7 * t)).to_radians();
    let eccentricity = 0.016_708_634 - t * (0.000_042_037 + 0.000_000_126_7 * t);
    let centre = anomaly.sin() * (1.914_602 - t * (0.004_817 + 0.000_014 * t))
        + (2.0 * anomaly).sin() * (0.019_993 - 0.000_101 * t)
        + (3.0 * anomaly).sin() * 0.000_289;
    let node = (125.04 - 1_934.136 * t).to_radians();
    let apparent_long =
        (mean_long.to_degrees() + centre - 0.005_69 - 0.004_78 * node.sin()).to_radians();
    let obliquity_arcsec = 21.448 - t * (46.815 + t * (0.000_59 - t * 0.001_813));
    let obliquity =
        (23.0 + (26.0 + obliquity_arcsec / 60.0) / 60.0 + 0.002_56 * node.cos()).to_radians();
    let declination = (obliquity.sin() * apparent_long.sin()).asin().to_degrees();

    let y = (obliquity / 2.0).tan().powi(2);
    let equation = y * (2.0 * mean_long).sin() - 2.0 * eccentricity * anomaly.sin()
        + 4.0 * eccentricity * y * anomaly.sin() * (2.0 * mean_long).cos()
        - 0.5 * y * y * (4.0 * mean_long).sin()
        - 1.25 * eccentricity * eccentricity * (2.0 * anomaly).sin();
    (declination, 4.0 * equation.to_degrees())
}

/// Julian centuries after J2000.0 at `utc_minutes` after 00:00 UTC of `day`.
pub fn julian_century(day: i64, utc_minutes: f64) -> f64 {
    // 1970-01-01T00:00Z is JD 2440587.5; J2000.0 is JD 2451545.0.
    (day as f64 + utc_minutes / MINUTES_PER_DAY - 10_957.5) / 36_525.0
}

/// Hour angle in degrees at which the sun stands at `zenith`, or `None` when it
/// never does on that day (polar day or polar night).
pub fn hour_angle(latitude: f64, declination: f64, zenith: f64) -> Option<f64> {
    let (lat, dec) = (latitude.to_radians(), declination.to_radians());
    let cos_ha = zenith.to_radians().cos() / (lat.cos() * dec.cos()) - lat.tan() * dec.tan();
    (-1.0..=1.0)
        .contains(&cos_ha)
        .then(|| cos_ha.acos().to_degrees())
}

/// Which event of the day to solve for.
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Event {
    /// The sun climbs through the zenith angle.
    Rising(f64),
    /// The sun crosses the meridian.
    Noon,
    /// The sun sinks through the zenith angle.
    Setting(f64),
}

/// Time of `event` in minutes after 00:00 UTC of `day`.
///
/// The position is evaluated at the event itself, by repeated substitution.
pub fn event_utc_minutes(latitude: f64, longitude: f64, day: i64, event: Event) -> Option<f64> {
    let mut minutes = 720.0;
    for _ in 0..PASSES {
        let (declination, equation) = sun_position(julian_century(day, minutes));
        let angle = match event {
            Event::Rising(zenith) => hour_angle(latitude, declination, zenith)?,
            Event::Noon => 0.0,
            Event::Setting(zenith) => -hour_angle(latitude, declination, zenith)?,
        };
        minutes = 720.0 - 4.0 * (longitude + angle) - equation;
    }
    Some(minutes)
}

fn valencia_event(day: i64, event: Event) -> f64 {
    event_utc_minutes(VALENCIA_LAT, VALENCIA_LON, day, event)
        .expect("the sun rises and sets every day at 39 degrees north")
}

/// Daylight of `day` at Valencia in seconds.
pub fn daylight_secs(day: i64) -> f64 {
    60.0 * (valencia_event(day, Event::Setting(ZENITH_SUNRISE))
        - valencia_event(day, Event::Rising(ZENITH_SUNRISE)))
}

fn solar_day(day: i64, previous_daylight: f64) -> SolarDay {
    let local = |event| {
        let minutes = valencia_event(day, event);
        minutes * 60.0 + madrid_offset_secs(day, minutes) as f64
    };
    let sunrise_utc = valencia_event(day, Event::Rising(ZENITH_SUNRISE));
    let noon_utc = valencia_event(day, Event::Noon);
    let (declination_deg, equation) = sun_position(julian_century(day, noon_utc));
    let daylight = daylight_secs(day);
    let date = date_of(day);
    SolarDay {
        date,
        day_of_year: (day
            - day_number(Date {
                month: 1,
                day: 1,
                ..date
            })
            + 1) as u32,
        dawn_local_secs: local(Event::Rising(ZENITH_CIVIL)),
        sunrise_local_secs: local(Event::Rising(ZENITH_SUNRISE)),
        noon_local_secs: local(Event::Noon),
        sunset_local_secs: local(Event::Setting(ZENITH_SUNRISE)),
        dusk_local_secs: local(Event::Setting(ZENITH_CIVIL)),
        daylight_secs: daylight,
        daily_delta_secs: daylight - previous_daylight,
        declination_deg,
        equation_of_time_secs: equation * 60.0,
        utc_offset_secs: madrid_offset_secs(day, sunrise_utc),
    }
}

/// `n` consecutive days from 1 January 2027. The first delta uses 31 December 2026.
///
/// Beyond 2027 this is synthetic input for the algorithms: NOAA's formulas are
/// a fit for the centuries around 2000, and the clock rule is assumed.
pub fn days_from_2027(n: usize) -> Vec<SolarDay> {
    let first = day_number(Date {
        year: YEAR,
        month: 1,
        day: 1,
    });
    let mut previous = daylight_secs(first - 1);
    (first..)
        .take(n)
        .map(|day| {
            let record = solar_day(day, previous);
            previous = record.daylight_secs;
            record
        })
        .collect()
}

/// The 365 records of 2027.
pub fn year_2027() -> Vec<SolarDay> {
    days_from_2027(365)
}
