//! What the year looks like, and what it is not.

use glam::Vec3;

use super::year::{above, day_x, light};
use super::{phase, stage, titled, under};
use crate::layout::{
    hours_and_minutes, minutes_and_seconds, Align, Color, Label, Scene, Solid, AMBER, BLUE, DARK,
    MARGIN_X, RED,
};
use crate::solar_ephemeris::{days_from_2027, SolarDay};

/// Height of the column of the twentieth day.
const TALLEST: f32 = 12.0;
/// From one of the twenty columns to the next.
const STEP: f32 = 1.56;
const FIRST: f32 = -14.5;

/// Daylight of the 20 days after a date of 2027, less that of the date, in seconds.
fn twenty_gains(month: u32, day: u32) -> Vec<f64> {
    let days = days_from_2027(365 + 20);
    let from = days
        .iter()
        .skip_while(|d| (d.date.month, d.date.day) != (month, day));
    let light: Vec<f64> = from.take(21).map(|d| d.daylight_secs).collect();
    light[1..].iter().map(|secs| secs - light[0]).collect()
}

/// Seconds of daylight gained 10 and 20 days after a date of 2027.
pub fn gains(month: u32, day: u32) -> (f64, f64) {
    let all = twenty_gains(month, day);
    (all[9], all[19])
}

/// 0:45. The warning, before any shape has a name.
pub fn warning(year: &[SolarDay], p: f32) -> Scene {
    let mut scene = titled(stage(3.0), "These curves only LOOK like");
    scene.labels[0].px = 96.0;
    scene.labels[0].y = 130.0;
    let second = "the ones we will meet in code.";
    scene
        .labels
        .push(Label::new(second, 96.0, MARGIN_X, 250.0, Align::Left));
    let hour = super::HOUR + (0.48 - super::HOUR) * phase(p, 0.0, 0.3);
    scene.solids = light(year, hour, day_x, 0.0814, 1.4);
    scene
}

/// Twenty columns, one for each day after a date. Nine stand from the start, or the
/// page would be empty; the tenth rises when the voice names it, then the others.
fn twenty(p: f32, title: &str, date: (u32, u32), color: Color) -> Scene {
    let mut scene = titled(stage(0.0), title);
    let gains = twenty_gains(date.0, date.1);
    for (i, gain) in gains.iter().enumerate() {
        let start = 0.14 + 0.046 * (i as f32 - 9.0);
        let grown = if i < 9 {
            1.0
        } else {
            phase(p, start, start + 0.06)
        };
        let height = (gain / gains[19]) as f32 * TALLEST * grown;
        let tenth = i % 10 == 9;
        let solid = Solid::standing(
            FIRST + STEP * i as f32,
            0.6,
            Vec3::new(1.2, height, 1.2),
            if tenth { RED } else { color },
        );
        if height > 0.0 {
            scene.solids.push(solid);
        }
        if tenth && grown == 1.0 {
            let [_, top, right, _] = scene.view.bounds(&solid);
            let text = minutes_and_seconds(*gain);
            let lift = if i == 9 { 90.0 } else { 62.0 };
            scene
                .labels
                .push(Label::new(text, 64.0, right, top - lift, Align::Right));
            let days = format!("{} days", i + 1);
            let mut name = under(&scene.view, &solid, &days, 48.0);
            name.x = name.x.min(1_824.0 - name.width() / 2.0);
            scene.labels.push(name);
        }
    }
    scene
}

fn named(scene: &mut Scene, lines: &[&str]) {
    for (i, line) in lines.iter().enumerate() {
        let y = 250.0 + 70.0 * i as f32;
        scene
            .labels
            .push(Label::new(*line, 56.0, MARGIN_X, y, Align::Left));
    }
}

/// 0:57. The gain after the shortest day bends up.
pub fn after_shortest_day(p: f32) -> Scene {
    let mut scene = twenty(p, "Light gained after 22 December", (12, 22), AMBER);
    if p > 0.78 {
        named(
            &mut scene,
            &["bends up, like n × n,", "near the shortest day"],
        );
    }
    scene
}

/// 1:12. In March the gain is a straight line: an edge lies on the tops.
pub fn in_march(p: f32) -> Scene {
    let mut scene = twenty(p, "Light gained after 8 March", (3, 8), BLUE);
    let laid = phase(p, 0.74, 0.86);
    if laid > 0.0 {
        let slope = TALLEST / 20.0 / STEP;
        let width = 20.4 * STEP * laid;
        let start = FIRST - STEP;
        let size = Vec3::new(width, 0.16, 1.4);
        let mut edge = Solid::standing(start + width / 2.0, 0.7, size, DARK);
        edge.base.y = width / 2.0 * slope;
        edge.slope = slope;
        scene.solids.push(edge);
    }
    if laid == 1.0 {
        named(&mut scene, &["straight, like n"]);
    }
    scene
}

/// 1:20. Daylight has a limit; the work of a program has none.
pub fn limit(year: &[SolarDay], p: f32) -> Scene {
    const HOUR: f32 = 0.62;
    const DAY: f32 = 0.0674;
    let view = stage(0.0);
    let place = |day: &SolarDay| -16.4 + (day.day_of_year as f32 - 0.5) * DAY;
    let mut scene = titled(view, "A picture, not a proof");
    scene.solids = light(year, HOUR, place, DAY, 1.0);
    let longest = &year[171];
    let top = (longest.daylight_secs / 3600.0) as f32 * HOUR;
    let width = 365.0 * DAY * phase(p, 0.02, 0.2);
    let mut bar = Solid::standing(-16.4 + width / 2.0, 1.2, Vec3::new(width, 0.2, 1.4), DARK);
    bar.base.y = top;
    scene.solids.push(bar);
    if p > 0.2 {
        let text = format!("limit: {}", hours_and_minutes(longest.daylight_secs));
        let y = above(&view, 0.0, top + 1.2).y;
        scene
            .labels
            .push(Label::new(text, 64.0, MARGIN_X, y, Align::Left));
    }
    if p > 0.3 {
        let at = above(&view, place(longest), 6.2);
        let text = "flat for a few days";
        scene
            .labels
            .push(Label::new(text, 60.0, at.x, at.y, Align::Middle));
    }
    let grown = phase(p, 0.5, 1.0);
    if grown > 0.0 {
        let size = Vec3::new(3.6, 24.0 * grown, 2.0);
        scene.solids.push(Solid::standing(13.4, 1.0, size, RED));
    }
    if p > 0.8 {
        let x = above(&view, 11.3, 0.0).x - 20.0;
        let text = "a program has no such limit";
        scene
            .labels
            .push(Label::new(text, 56.0, x, 250.0, Align::Right));
    }
    scene
}
