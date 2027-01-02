//! The five algorithms at work. Every height is linear in the number of steps.

use glam::Vec3;

use super::{
    amount, big_o, code_lines, phase, stage, titled, under, FLOOR_Y, RECORDED_COUNTS, SHOWN,
};
use crate::complexity_bench::{spring_samples, SIZES, TWELVE_HOURS};
use crate::layout::{
    grouped, times, Align, Label, Scene, Solid, AMBER, BLUE, DARK, MARGIN_X, RED, SAND, WHITE,
    WIDTH,
};

/// Pieces of `complexity_bench.rs`, cut out by the build: look-up, scan, all pairs.
pub const EXCERPTS: [&str; 3] = include!(concat!(env!("OUT_DIR"), "/excerpts.rs"));

/// The slab of all records.
const SLAB: f32 = 34.0;
/// Width of a tower, and its height for n steps.
const TOWER: f32 = 4.0;
const SCAN_HEIGHT: f32 = 0.8;
/// Higher than the picture: a tower that leaves it ends here.
const OUT: f32 = 26.0;
/// Rows of the triangle of pairs.
const ROWS: usize = 48;

fn slab(width: f32, height: f32, color: crate::layout::Color) -> Solid {
    Solid::standing(0.0, 2.0, Vec3::new(width, height, 4.0), color)
}

fn records_name(n: u64) -> Label {
    let text = format!("{} records", grouped(n));
    Label::new(text, 48.0, WIDTH / 2.0, FLOOR_Y, Align::Middle)
}

/// 1:35. n is the number of records.
pub fn records(p: f32) -> Scene {
    let mut scene = titled(stage(0.0), "Big-O: how work grows when data grows");
    let shown = (1.0 + 23.0 * phase(p, 0.05, 0.9)).floor();
    for i in 0..shown as usize {
        let x = -16.1 + 1.4 * i as f32;
        let size = Vec3::new(1.1, 4.0, 1.1);
        scene.solids.push(Solid::standing(x, 0.5, size, SAND));
    }
    let n = Label::new(
        format!("n = {shown}"),
        200.0,
        WIDTH / 2.0,
        430.0,
        Align::Middle,
    );
    scene.labels.push(n);
    if p > 0.66 {
        let text = "n: the number of records";
        scene
            .labels
            .push(Label::new(text, 64.0, WIDTH / 2.0, 600.0, Align::Middle));
    }
    scene
}

/// 1:45. One record leaves the slab.
pub fn look_up(counts: &[u64; 5], p: f32) -> Scene {
    let mut scene = titled(stage(0.0), "Read one record");
    scene
        .labels
        .extend(code_lines(EXCERPTS[0], MARGIN_X, 200.0));
    let height = 4.2;
    scene.solids.push(slab(SLAB, height, SAND));
    let up = phase(p, 0.1, 0.45);
    let mut cube = Solid::standing(0.0, 1.0, Vec3::splat(2.0), RED);
    cube.base.y = height - 2.1 + 3.4 * up;
    scene.solids.push(cube);
    if p > 0.5 {
        let x = scene.view.bounds(&cube)[2] + 40.0;
        let y = scene.view.bounds(&cube)[1] + 20.0;
        let text = amount(
            &grouped(counts[0]),
            "record read, measured",
            x,
            y,
            Align::Left,
        );
        scene.labels.extend(text);
        scene.labels.push(big_o("O(1)"));
    }
    scene.labels.push(records_name(counts[2]));
    scene
}

/// The ranges that the search of 12 hours throws away among `n` samples, in
/// order, and the place that is left.
pub fn search_path(n: usize) -> (Vec<(usize, usize)>, usize) {
    let samples = spring_samples(n);
    let (mut low, mut high) = (0, n);
    let mut cuts = Vec::new();
    while low < high {
        let mid = low + (high - low) / 2;
        if samples[mid].daylight_secs < TWELVE_HOURS {
            cuts.push((low, mid + 1));
            low = mid + 1;
        } else {
            cuts.push((mid, high));
            high = mid;
        }
    }
    (cuts, low)
}

/// 1:52. Each step throws one half away; what is thrown away lies flat.
pub fn search(counts: &[u64; 5], cuts: &[(f32, f32)], p: f32) -> Scene {
    let mut scene = titled(stage(0.0), "Search a sorted list: cut it in half");
    let time = phase(p, 0.0, 1.0).min(p) * 1.12 * cuts.len() as f32;
    let (mut low, mut high) = (0.0_f32, 1.0_f32);
    let mut done = 0_u64;
    let place = |part: f32| (part - 0.5) * SLAB;
    for (i, &(from, to)) in cuts.iter().enumerate() {
        let fallen = phase(time, i as f32, i as f32 + 0.8);
        if fallen == 0.0 {
            break;
        }
        done += u64::from(fallen == 1.0);
        if from <= low {
            low = to;
        } else {
            high = from;
        }
        let (a, b) = (place(from), place(to));
        // A gap between the pieces, as long as they are wide enough.
        let gap = (0.2 * (b - a)).min(0.14) * fallen;
        let size = Vec3::new(b - a - gap, 8.0 - 7.2 * fallen, 4.0);
        let mut piece = Solid::standing((a + b) / 2.0, 2.0, size, SAND);
        piece.sides = b - a > 0.3;
        scene.solids.push(piece);
    }
    // Too thin to draw at the end: then a mark of 6 pixels shows the place.
    let (a, b) = (place(low), place(high));
    let size = Vec3::new((b - a).max(0.12), 8.0, 4.1);
    scene
        .solids
        .push(Solid::standing((a + b) / 2.0, 2.05, size, BLUE));

    let all = done == counts[1];
    let unit = if all {
        "comparisons, measured"
    } else {
        "comparisons"
    };
    scene.labels.extend(amount(
        &done.to_string(),
        unit,
        MARGIN_X,
        230.0,
        Align::Left,
    ));
    let list = format!("made-up sorted list, {} values", grouped(counts[2]));
    scene
        .labels
        .push(Label::new(list, 48.0, 840.0, 230.0, Align::Left));
    if p > 0.6 {
        scene.labels.push(big_o("O(log n)"));
        let text = "log n: how often you can cut n in half";
        scene
            .labels
            .push(Label::new(text, 48.0, 840.0, 300.0, Align::Left));
    }
    if p > 0.85 {
        let text = "real days, 1 January to 21 June: 172 days, 7 (at most 8), measured";
        scene
            .labels
            .push(Label::new(text, 42.0, MARGIN_X, 420.0, Align::Left));
    }
    scene
}

/// 2:03. A front passes over every record once.
pub fn scan(counts: &[u64; 5], p: f32) -> Scene {
    let mut scene = titled(stage(0.0), "Look at every record once");
    scene
        .labels
        .extend(code_lines(EXCERPTS[1], MARGIN_X, 200.0));
    let passed = phase(p, 0.08, 0.85);
    let height = 4.2;
    for (from, to, color) in [(0.0, passed, BLUE), (passed, 1.0, SAND)] {
        if to > from {
            let mut part = slab(SLAB * (to - from), height, color);
            part.base.x = SLAB * ((from + to) / 2.0 - 0.5);
            scene.solids.push(part);
        }
    }
    let visited = (counts[2] as f32 * passed).round() as u64;
    let unit = if passed == 1.0 {
        "visited, measured"
    } else {
        "visited"
    };
    let text = amount(&grouped(visited), unit, MARGIN_X, 440.0, Align::Left);
    scene.labels.extend(text);
    if p > 0.6 {
        scene.labels.push(big_o("O(n)"));
    }
    scene.labels.push(records_name(counts[2]));
    scene
}

fn tower(x: f32, count: u64, n: u64, color: crate::layout::Color) -> Solid {
    let height = SCAN_HEIGHT * (count as f64 / n as f64) as f32;
    Solid::standing(x, 2.0, Vec3::new(TOWER, height.min(OUT), TOWER), color)
}

/// 2:10. Columns move into order; two towers compare the work.
pub fn sort(counts: &[u64; 5], bars: &[(f32, usize)], p: f32) -> Scene {
    let mut scene = titled(stage(3.0), "Sort the records");
    let [_, _, scan, sort, _] = *counts;
    let sorted = phase(p, 0.1, 0.75);
    for (from, &(sunset, to)) in bars.iter().enumerate() {
        let place = from as f32 + (to as f32 - from as f32) * sorted;
        let size = Vec3::new(0.56, (sunset - 17.0) * 2.3, 1.0);
        scene
            .solids
            .push(Solid::standing(-16.6 + 0.66 * place, 1.5, size, SAND));
    }
    let taller = Label::new("taller = later sunset", 48.0, MARGIN_X, 196.0, Align::Left);
    let shown = format!(
        "{} of the {} sunsets",
        SHOWN.min(scan as usize),
        grouped(scan)
    );
    scene.labels.push(taller);
    scene
        .labels
        .push(Label::new(shown, 48.0, MARGIN_X, FLOOR_Y, Align::Left));
    let line = Solid::standing(-0.15, 1.5, Vec3::new(0.08, 13.4, 0.08), DARK);
    scene.solids.push(line);

    let (low, high) = (tower(4.6, scan, scan, BLUE), tower(14.0, sort, scan, RED));
    scene.solids.extend([low, high]);
    scene.labels.push(under(&scene.view, &low, "scan", 48.0));
    scene.labels.push(under(&scene.view, &high, "sort", 48.0));
    let [left, top, right, _] = scene.view.bounds(&low);
    let middle = (left + right) / 2.0;
    for (text, px, y) in [
        (grouped(scan), 64.0, 120.0),
        ("visited, measured".into(), 42.0, 48.0),
    ] {
        scene
            .labels
            .push(Label::new(text, px, middle, top - y, Align::Middle));
    }
    let x = scene.view.bounds(&high)[0] - 30.0;
    for (text, px, y) in [
        (grouped(sort), 96.0, 330.0),
        ("comparisons, measured".into(), 42.0, 414.0),
    ] {
        scene.labels.push(Label::new(text, px, x, y, Align::Right));
    }
    let ratio = format!("{}×", times(sort, scan));
    if high.size.y > 4.0 {
        let face = scene.view.project(Vec3::new(14.0, high.size.y / 2.0, 2.0));
        let mut ratio = Label::new(ratio, 92.0, face.x, face.y, Align::Middle);
        ratio.color = WHITE;
        scene.labels.push(ratio);
    } else {
        let text = format!("{ratio} the scan");
        scene
            .labels
            .push(Label::new(text, 64.0, x, 500.0, Align::Right));
    }
    scene.labels.push(big_o("O(n log n)"));
    scene
}

/// Steps of 0, 1, 2 ... cells: each record meets those before it. Without the
/// diagonal, k rows have k (k - 1) / 2 cells. `built` is the part that stands.
pub(super) fn triangle(left: f32, side: f32, built: f32) -> Vec<Solid> {
    let cell = side / ROWS as f32;
    let step = |i: usize| {
        let height = cell
            * i as f32
            * phase(
                built * 1.3,
                0.3 * i as f32 / ROWS as f32,
                1.0 + 0.3 * i as f32 / ROWS as f32,
            );
        let size = Vec3::new(cell + 0.0005, height, side / 5.0);
        Solid {
            sides: i == ROWS - 1,
            ..Solid::standing(left + (i as f32 + 0.5) * cell, 1.0, size, RED)
        }
    };
    (1..ROWS).map(step).filter(|s| s.size.y > 0.0).collect()
}

/// The diagonal and the cells above it, `rest` of them left.
fn mirrored_half(left: f32, side: f32, rest: f32) -> Vec<Solid> {
    let cell = side / ROWS as f32;
    let column = |i: usize| {
        let gone = cell * i as f32;
        let size = Vec3::new(cell + 0.0005, (side - gone) * rest, side / 5.0);
        let mut column = Solid::standing(left + (i as f32 + 0.5) * cell, 1.0, size, SAND);
        column.base.y = gone;
        column.sides = i == 0 || i == ROWS - 1;
        column
    };
    (0..ROWS).map(column).filter(|s| s.size.y > 0.0).collect()
}

/// 2:21. n × n cells; the diagonal and the mirrored half go, the pairs stay.
pub fn pairs(p: f32) -> Scene {
    const SIDE: f32 = 15.1;
    const LEFT: f32 = -17.3;
    let mut scene = titled(stage(16.0), "Compare every pair");
    scene.solids = triangle(LEFT, SIDE, 1.0);
    scene
        .solids
        .extend(mirrored_half(LEFT, SIDE, 1.0 - phase(p, 0.12, 0.4)));
    let x = 960.0;
    scene.labels.extend(code_lines(EXCERPTS[2], x, 200.0));
    if p > 0.42 {
        let count = grouped(RECORDED_COUNTS[3][4]);
        scene
            .labels
            .push(Label::new("10,000 records:", 48.0, x, 430.0, Align::Left));
        scene
            .labels
            .extend(amount(&count, "pairs, measured", x, 540.0, Align::Left));
    }
    let small = phase(p, 0.5, 0.62);
    if small > 0.0 {
        scene.solids.extend(triangle(0.0, SIDE / 10.0, small));
    }
    if small == 1.0 {
        let text = format!("{} pairs, measured", grouped(RECORDED_COUNTS[2][4]));
        scene.labels.push(Label::new(
            "1,000 records:",
            48.0,
            1_110.0,
            780.0,
            Align::Left,
        ));
        scene
            .labels
            .push(Label::new(text, 48.0, 1_110.0, 850.0, Align::Left));
        let text = "10 times the data, 100 times the area";
        scene.labels.push(Label::new(
            text,
            42.0,
            WIDTH - MARGIN_X,
            FLOOR_Y,
            Align::Right,
        ));
    }
    if p > 0.74 {
        scene.labels.push(big_o("O(n²)"));
    }
    scene
}

/// 2:34. The tower of the pairs leaves the picture.
pub fn pair_tower(counts: &[u64; 5], p: f32) -> Scene {
    let mut scene = titled(stage(0.0), "Every pair, on the same scale");
    let [_, _, scan, sort, pairs] = *counts;
    let mut last = tower(14.0, pairs, scan, RED);
    last.size.y *= phase(p, 0.05, 0.7).max(0.01);
    let towers = [
        (tower(-14.5, scan, scan, BLUE), "scan"),
        (tower(-8.5, sort, scan, AMBER), "sort"),
        (last, "pairs"),
    ];
    for (solid, name) in towers {
        scene.labels.push(under(&scene.view, &solid, name, 48.0));
        scene.solids.push(solid);
    }
    if p > 0.5 {
        let x = scene.view.bounds(&last)[0] - 40.0;
        let text = amount(&grouped(pairs), "pairs, measured", x, 300.0, Align::Right);
        scene.labels.extend(text);
        let text = format!("{} times the scan", times(pairs, scan));
        scene
            .labels
            .push(Label::new(text, 64.0, x, 520.0, Align::Right));
        if scan == SIZES[4] as u64 {
            let text = "3.9 s on one desktop computer";
            scene
                .labels
                .push(Label::new(text, 42.0, x, 620.0, Align::Right));
        }
    }
    scene
}

/// 2:55. Five kinds of growth on one linear scale, at 100,000 records.
pub fn five_growths(p: f32) -> Scene {
    /// Height of n log n, and the least height that can be seen: 6 pixels.
    const TALL: f64 = 15.9;
    const LEAST: f32 = 0.119;
    let mut scene = titled(stage(0.0), "How does the work grow?");
    let counts = RECORDED_COUNTS[4];
    // They stand a little from the start, or the page would be empty.
    let grown = 0.15 + 0.85 * phase(p, 0.05, 0.85);
    let places = [
        (-14.6, "1", SAND),
        (-8.9, "log n", AMBER),
        (-3.2, "n", BLUE),
        (5.6, "n log n", AMBER),
        (13.6, "all pairs", RED),
    ];
    for (count, (x, name, color)) in counts.into_iter().zip(places) {
        let height = (count as f64 / counts[3] as f64 * TALL).min(f64::from(OUT)) as f32;
        let size = Vec3::new(3.4, (height * grown).max(LEAST), 2.0);
        let solid = Solid::standing(x, 0.5, size, color);
        scene.labels.push(under(&scene.view, &solid, name, 56.0));
        scene.solids.push(solid);
    }
    let over = |scene: &Scene, i: usize| {
        let [left, top, right, _] = scene.view.bounds(&scene.solids[i]);
        ((left + right) / 2.0, top)
    };
    let (one, top) = over(&scene, 0);
    let (log, _) = over(&scene, 1);
    let text = "too small to draw";
    let small = Label::new(text, 42.0, (one + log) / 2.0, top - 60.0, Align::Middle);
    scene.labels.push(small);
    if grown == 1.0 {
        let (x, top) = over(&scene, 2);
        scene.labels.push(Label::new(
            grouped(counts[2]),
            48.0,
            x,
            top - 50.0,
            Align::Middle,
        ));
        let x = scene.view.bounds(&scene.solids[3])[0] - 30.0;
        for (text, px, y) in [
            (grouped(counts[3]), 64.0, 330.0),
            ("measured".into(), 42.0, 396.0),
        ] {
            scene.labels.push(Label::new(text, px, x, y, Align::Right));
        }
    }
    scene
}
