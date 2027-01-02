//! The daylight of 2027: 365 columns, from single days to the whole year.

use glam::Vec3;

use super::{phase, stage, titled, TITLE_Y};
use crate::layout::{
    hours_and_minutes, Align, Label, Scene, Solid, View, AMBER, BLUE, DARK, MARGIN_X, RED, SAND,
    WIDTH,
};
use crate::solar_ephemeris::SolarDay;

/// Height of one hour.
pub const HOUR: f32 = 0.555;
/// Left end of 1 January, and the width of a day.
const LEFT: f32 = -12.7;
const DAY: f32 = 0.0814;
/// Neighbours overlap a little, or light shows between them.
const OVERLAP: f32 = 0.002;
/// How far night, twilight and daylight come forward.
const NIGHT: f32 = 0.5;
const TWILIGHT: f32 = 0.9;
const DAYLIGHT: f32 = 1.4;
/// Days from edge to edge in the close view, compared with the whole year.
const CLOSE: f32 = 17.0;
/// The camera turns this far to each side of the year.
const TURN: f32 = 3.0;
/// How high the row of hours of light is, for each hour.
const ROW: f32 = 0.2;

const MONTHS: [&str; 12] = [
    "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
];

fn hours(secs: f64) -> f32 {
    secs as f32 / 3600.0
}

/// Middle of a day of the year.
pub(super) fn day_x(day: &SolarDay) -> f32 {
    LEFT + (day.day_of_year as f32 - 0.5) * DAY
}

/// Whether a day is at an end of the year or beside a clock change.
fn beside_step(year: &[SolarDay], i: usize) -> bool {
    let clock = |j: usize| year.get(j).map(|day| day.utc_offset_secs);
    let before = i.checked_sub(1).and_then(clock);
    before != clock(i) || clock(i + 1) != clock(i)
}

/// How far apart the days stand: 1 is the whole year, more is closer.
struct Spread {
    factor: f32,
    /// Part of its place that a day fills.
    fill: f32,
}

const WHOLE: Spread = Spread {
    factor: 1.0,
    fill: 1.0,
};

/// Night, twilight, daylight, twilight, night of each day, one above the other.
/// Side walls between equal neighbours cannot be seen, but leave hairlines.
fn columns(year: &[SolarDay], spread: &Spread) -> Vec<Solid> {
    let middle = &year[171];
    let mut solids = Vec::new();
    for (i, day) in year.iter().enumerate() {
        let away = (day_x(day) - day_x(middle)) * spread.factor;
        let x = away + day_x(middle) / spread.factor;
        if x.abs() > 24.0 {
            continue;
        }
        let edges = [
            0.0,
            hours(day.dawn_local_secs),
            hours(day.sunrise_local_secs),
            hours(day.sunset_local_secs),
            hours(day.dusk_local_secs),
            24.0,
        ];
        let parts = [
            (SAND, NIGHT),
            (BLUE, TWILIGHT),
            (AMBER, DAYLIGHT),
            (BLUE, TWILIGHT),
            (SAND, NIGHT),
        ];
        for (pair, (color, depth)) in edges.windows(2).zip(parts) {
            let width = DAY * spread.factor * spread.fill + OVERLAP;
            let size = Vec3::new(width, (pair[1] - pair[0]) * HOUR, depth);
            let mut part = Solid::standing(x, depth, size, color);
            part.base.y = pair[0] * HOUR;
            part.sides = spread.fill < 1.0 || (beside_step(year, i) && color != SAND);
            solids.push(part);
        }
    }
    solids
}

/// One column for each day, as high as its daylight is long.
pub(super) fn light(
    year: &[SolarDay],
    hour: f32,
    place: impl Fn(&SolarDay) -> f32,
    width: f32,
    front: f32,
) -> Vec<Solid> {
    let column = |(i, day): (usize, &SolarDay)| {
        let size = Vec3::new(width + OVERLAP, hours(day.daylight_secs) * hour, 1.0);
        Solid {
            sides: i == 0 || i == year.len() - 1,
            ..Solid::standing(place(day), front, size, AMBER)
        }
    };
    year.iter().enumerate().map(column).collect()
}

/// 0:12. About 26 single days; then they move together into the whole year.
pub fn single_days(year: &[SolarDay], p: f32) -> Scene {
    let together = phase(p, 0.38, 1.0);
    let spread = Spread {
        factor: CLOSE.powf(1.0 - together),
        fill: 0.47 + 0.53 * phase(together, 0.5, 1.0),
    };
    let view = stage(-TURN - 3.0 * (1.0 - phase(p, 0.0, 1.0)));
    let mut scene = titled(view, "Each bar is one day");
    scene.solids = columns(year, if together < 1.0 { &spread } else { &WHOLE });
    scene
}

/// 0:20. The whole year, with the longest and the shortest day.
pub fn whole(year: &[SolarDay], p: f32) -> Scene {
    let mut scene = titled(
        stage(-TURN + TURN * phase(p, 0.0, 1.0)),
        "A year of daylight",
    );
    scene.labels[0].px = 64.0;
    scene.solids = columns(year, &WHOLE);
    for (index, name, align) in [
        (171, "21 June", Align::Middle),
        (355, "22 December", Align::Right),
    ] {
        let day = &year[index];
        let x = scene
            .view
            .project(Vec3::new(day_x(day), 24.0 * HOUR, DAYLIGHT))
            .x;
        let x = if align == Align::Right {
            WIDTH - MARGIN_X
        } else {
            x
        };
        let length = hours_and_minutes(day.daylight_secs);
        scene.labels.push(Label::new(name, 48.0, x, 86.0, align));
        scene.labels.push(Label::new(length, 72.0, x, 162.0, align));
        scene.solids.extend(marker(day));
    }
    add_scale(&mut scene, &[0, 6, 12, 18, 24]);
    add_months(&mut scene, year);
    scene
}

/// A measure in front of a day: a bar from sunrise to sunset with two end
/// pieces, and a thin line up to its text.
fn marker(day: &SolarDay) -> [Solid; 4] {
    let (x, low) = (day_x(day), hours(day.sunrise_local_secs) * HOUR);
    let (height, thick) = (hours(day.daylight_secs) * HOUR, 0.24);
    let top = low + height;
    let piece = |base: f32, width: f32, height: f32| {
        let size = Vec3::new(width, height, 0.4);
        let mut solid = Solid::standing(x, DAYLIGHT + 1.0, size, RED);
        solid.base.y = base;
        solid
    };
    [
        piece(low, 0.42, height),
        piece(low, 1.5, thick),
        piece(top - thick, 1.5, thick),
        piece(top, 0.1, 24.0 * HOUR + 0.25 - top),
    ]
}

/// Times of day at the left, each with a tick at its height.
fn add_scale(scene: &mut Scene, hours: &[u8]) {
    for &hour in hours {
        let size = Vec3::new(0.6, 0.06, 0.1);
        let mut tick = Solid::standing(LEFT - 0.45, NIGHT, size, DARK);
        tick.base.y = f32::from(hour) * HOUR - size.y / 2.0;
        let [left, top, _, bottom] = scene.view.bounds(&tick);
        let (x, y) = (left - 14.0, (top + bottom) / 2.0);
        let name = format!("{hour}:00");
        scene
            .labels
            .push(Label::new(name, 48.0, x, y, Align::Right));
        scene.solids.push(tick);
    }
}

/// The name of each month under its middle, inside the margins.
fn add_months(scene: &mut Scene, year: &[SolarDay]) {
    for (month, name) in (1..).zip(MONTHS) {
        let days = year.iter().filter(|d| d.date.month == month);
        let x: Vec<f32> = days.map(day_x).collect();
        let middle = (x[0] + x[x.len() - 1]) / 2.0;
        let x = scene.view.project(Vec3::new(middle, 0.0, DAYLIGHT)).x;
        let mut label = Label::new(name, 42.0, x, 994.0, Align::Middle);
        let most = WIDTH - MARGIN_X - label.width() / 2.0;
        label.x = label.x.min(most);
        scene.labels.push(label);
    }
}

/// 0:31. The clock jumps twice; the hours of light in front do not.
pub fn clock_changes(year: &[SolarDay], p: f32) -> Scene {
    let view = stage(TURN * phase(p, 0.0, 1.0));
    let mut scene = Scene {
        view,
        solids: columns(year, &WHOLE),
        labels: Vec::new(),
    };
    for (index, from, date, change) in [
        (86, 0.0, "28 March", "clock +1 h"),
        (303, 0.36, "31 October", "clock -1 h"),
    ] {
        let grown = phase(p, from, from + 0.16);
        let x = day_x(&year[index]) - DAY / 2.0;
        let size = Vec3::new(0.16, (24.0 * HOUR + 0.3) * grown, 0.16);
        scene
            .solids
            .push(Solid::standing(x, DAYLIGHT + 0.3, size, DARK));
        if grown == 1.0 {
            let x = view.project(Vec3::new(x, 24.0 * HOUR, DAYLIGHT)).x;
            let y = TITLE_Y - 10.0;
            scene
                .labels
                .push(Label::new(date, 48.0, x, y, Align::Middle));
            scene
                .labels
                .push(Label::new(change, 64.0, x, y + 70.0, Align::Middle));
        }
    }
    let grown = phase(p, 0.7, 0.9);
    if grown > 0.0 {
        let row = light(year, ROW * grown, day_x, DAY, DAYLIGHT + 1.4);
        scene.solids.extend(row);
    }
    if grown == 1.0 {
        let middle = view.project(Vec3::new(0.0, 0.95, DAYLIGHT + 1.4));
        let text = "hours of light: no jump";
        let mut label = Label::new(text, 60.0, middle.x, middle.y, Align::Middle);
        label.x = view
            .project(Vec3::new(day_x(&year[171]), 0.95, DAYLIGHT + 1.4))
            .x;
        scene.labels.push(label);
    }
    // The row in front stands where midnight would be.
    add_scale(&mut scene, &[6, 12, 18, 24]);
    add_months(&mut scene, year);
    scene
}

/// 0:41. Night and twilight go, and the columns come down to the ground.
pub fn night_falls(year: &[SolarDay], p: f32) -> Scene {
    let mut scene = titled(stage(TURN), "Hours of light in each day");
    let (dark, down) = (1.0 - phase(p, 0.0, 0.45), 1.0 - phase(p, 0.4, 0.95));
    scene.solids = columns(year, &WHOLE);
    scene.solids.retain(|s| dark > 0.0 || s.color == AMBER);
    for solid in &mut scene.solids {
        if solid.color == AMBER {
            solid.base.y *= down;
            solid.sides = false;
            solid.size.z = 1.0;
            solid.base.z = DAYLIGHT - 0.5;
        } else {
            solid.size.y *= dark;
        }
    }
    add_months(&mut scene, year);
    scene
}

/// A point on the page above the columns of light.
pub(super) fn above(view: &View, x: f32, y: f32) -> glam::Vec2 {
    view.project(Vec3::new(x, y, 1.0))
}
