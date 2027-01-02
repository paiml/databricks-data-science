//! Every picture of the film as data, checked without a graphics card.

use glam::{Vec3, Vec4};
use valencia_big_o::complexity_bench::{
    first_day_above_12h, operation_counts, spring_samples, Count, RisingDaylight, SIZES,
};
use valencia_big_o::layout::*;
use valencia_big_o::scenes::*;
use valencia_big_o::solar_ephemeris::year_2027;
use valencia_big_o::timeline::{act_at, shots, Motion, FRAMES, STILLS};

const BENCHMARK: &str = include_str!("../data/benchmark-2027-01-01.json");
/// The largest size, as in the film.
const FILM: usize = SIZES.len() - 1;

fn film() -> Film {
    Film::new(FILM)
}

/// Frames all over the film: every 20th, and the ends of each still moment.
fn frames() -> Vec<u32> {
    let stills = STILLS.iter().flat_map(|&(a, b)| [a, b - 1, b % FRAMES]);
    (0..FRAMES).step_by(20).chain(stills).collect()
}

fn of(scene: &Scene, color: Color) -> Vec<&Solid> {
    scene.solids.iter().filter(|s| s.color == color).collect()
}

fn text(scene: &Scene) -> Vec<&str> {
    scene.labels.iter().map(|l| l.text.as_str()).collect()
}

fn label<'a>(scene: &'a Scene, text: &str) -> &'a Label {
    let found = scene.labels.iter().find(|l| l.text == text);
    found.unwrap_or_else(|| panic!("no {text} in {:?}", self::text(scene)))
}

/// Which solid and which side of it a pixel shows. `None` is the white page.
fn behind(scene: &Scene, x: f32, y: f32) -> Seen {
    let (px, py) = (x / WIDTH * 2.0 - 1.0, 1.0 - y / HEIGHT * 2.0);
    let back = scene.view.matrix().inverse() * Vec4::new(px, py, 0.5, 1.0);
    let way = back.truncate() / back.w - scene.view.eye;
    let mut nearest: Option<(f32, Color, usize)> = None;
    for solid in scene.solids.iter().filter(|s| s.slope == 0.0) {
        let low = solid.base - solid.size * Vec3::new(0.5, 0.0, 0.5) - scene.view.eye;
        let (a, b) = (low / way, (low + solid.size) / way);
        let enter = a.min(b);
        let t = enter.max_element();
        if t <= a.max(b).min_element() && nearest.is_none_or(|n| t < n.0) {
            let axis = (0..3).find(|&k| enter[k] == t).unwrap();
            nearest = Some((t, solid.color, axis));
        }
    }
    nearest.map(|(_, color, axis)| (color, axis))
}

type Seen = Option<(Color, usize)>;

/// All that lies behind a box: one thing only, when no edge runs through it.
fn backgrounds(scene: &Scene, [left, top, right, bottom]: [f32; 4]) -> Vec<Seen> {
    let mut seen = Vec::new();
    for point in 0..25 * 5 {
        let (column, row) = (point % 25, point / 25);
        let x = left + (right - left) * column as f32 / 24.0;
        let y = top + (bottom - top) * row as f32 / 4.0;
        let here = behind(scene, x, y);
        if !seen.contains(&here) {
            seen.push(here);
        }
    }
    seen
}

/// The least size of text. Contrast: dark on white 13.7, on sand 9.6, on amber
/// 6.7; white on red 4.0. Nothing else is allowed.
fn least_size(text: Color, behind: Seen) -> f32 {
    match (text, behind.map(|(color, _)| color)) {
        (DARK, None | Some(SAND) | Some(WHITE)) => 42.0,
        (DARK, Some(AMBER)) => 60.0,
        (WHITE, Some(RED)) => 90.0,
        _ => f32::MAX,
    }
}

fn overlap(p: [f32; 4], q: [f32; 4]) -> bool {
    p[0] < q[2] && q[0] < p[2] && p[1] < q[3] && q[1] < p[3]
}

/// Everything that is wrong with the text of a scene.
fn check_text(scene: &Scene, place: &str) -> Vec<String> {
    let mut wrong = Vec::new();
    for (i, label) in scene.labels.iter().enumerate() {
        let bounds = label.bounds();
        let name = format!("{place} \"{}\" {bounds:?}", label.text);
        let [left, top, right, bottom] = bounds;
        if left < 95.9 || right > 1_824.1 || top < 53.9 || bottom > 1_026.1 {
            wrong.push(format!("{name}: margin"));
        }
        let others = scene.labels[i + 1..].iter();
        let hit = others.filter(|other| overlap(bounds, other.bounds()));
        wrong.extend(hit.map(|other| format!("{name} and {}", other.text)));
        let seen = backgrounds(scene, bounds);
        if seen.len() > 1 {
            wrong.push(format!("{name} lies on {seen:?}"));
        } else if label.px < least_size(label.color, seen[0]) {
            wrong.push(format!("{name}: too small on {seen:?}"));
        }
    }
    wrong
}

#[test]
fn text_is_large_clear_and_never_crossed_by_an_edge() {
    let film = film();
    let wrong: Vec<String> = frames()
        .into_iter()
        .flat_map(|frame| check_text(&film.scene(frame), &format!("frame {frame}")))
        .collect();
    assert!(wrong.is_empty(), "{}", wrong.join("\n"));
}

#[test]
fn text_is_clear_for_every_size_of_the_slider() {
    let mut wrong = Vec::new();
    for size in 0..SIZES.len() {
        let film = Film::new(size);
        for (start, end) in STILLS {
            if act_at(start) == 2 {
                for frame in [start, end % FRAMES, end + 60] {
                    wrong.extend(check_text(
                        &film.scene(frame),
                        &format!("size {size} frame {frame}"),
                    ));
                }
            }
        }
    }
    assert!(wrong.is_empty(), "{}", wrong.join("\n"));
}

#[test]
fn every_picture_has_text_and_fills_the_screen() {
    let film = film();
    for (start, _) in STILLS {
        let scene = film.scene(start);
        assert!(!scene.labels.is_empty(), "{start}");
        let (mut low, mut high) = ([f32::MAX; 2], [f32::MIN; 2]);
        for solid in &scene.solids {
            let [l, t, r, b] = scene.view.bounds(solid);
            low = [low[0].min(l), low[1].min(t)];
            high = [high[0].max(r), high[1].max(b)];
        }
        let width = (high[0].min(WIDTH) - low[0].max(0.0)) / WIDTH;
        let height = (high[1].min(HEIGHT) - low[1].max(0.0)) / HEIGHT;
        assert!(width >= 0.7 || height >= 0.7, "{start}: {width} {height}");
    }
}

#[test]
fn a_scene_does_not_change_in_a_still_moment() {
    let (film, motion) = (film(), Motion::new());
    for (start, end) in STILLS {
        assert_eq!(motion.at(start), motion.at(end - 1));
        assert!(film.scene(start) == film.scene(end - 1), "{start}");
    }
}

#[test]
fn each_picture_differs_from_the_one_before() {
    let film = film();
    for cut in &shots()[1..] {
        assert!(film.scene(cut - 1) != film.scene(*cut), "{cut}");
    }
}

// The year

const CLOSE: u32 = 740;
const YEAR: u32 = 1_200;
const CLOCK: u32 = STILLS[4].0;

/// At "each bar is one day" the bars can be counted.
#[test]
fn the_year_begins_with_single_days_and_clear_gaps() {
    let film = film();
    for frame in [734, CLOSE, 873] {
        let scene = film.scene(frame);
        let mut days: Vec<[f32; 4]> = of(&scene, AMBER)
            .iter()
            .map(|s| {
                // The front face: the side walls are darker and do not hide a bar.
                let front = s.base + Vec3::Z * s.size.z / 2.0;
                let size = s.size * Vec3::new(1.0, 1.0, 0.0);
                scene.view.bounds(&Solid::new(front, size, AMBER))
            })
            .filter(|b| b[2] > 0.0 && b[0] < WIDTH)
            .collect();
        days.sort_by(|a, b| a[0].total_cmp(&b[0]));
        assert!((20..=30).contains(&days.len()), "{}", days.len());
        for pair in days.windows(2) {
            assert!(pair[1][0] - pair[0][2] >= 20.0, "{pair:?}");
        }
    }
    assert!(text(&film.scene(CLOSE)).contains(&"Each bar is one day"));
}

#[test]
fn the_pull_back_ends_in_the_picture_of_the_year() {
    let film = film();
    let (before, after) = (film.scene(1_199), film.scene(YEAR));
    assert_eq!(before.view, after.view);
    for color in [AMBER, BLUE, SAND] {
        assert_eq!(of(&before, color), of(&after, color));
    }
}

/// Columns of 24 hours: night, twilight, daylight, twilight, night.
#[test]
fn each_day_is_a_column_of_24_hours() {
    let scene = film().scene(YEAR);
    let (amber, blue, sand) = (of(&scene, AMBER), of(&scene, BLUE), of(&scene, SAND));
    assert_eq!((amber.len(), blue.len(), sand.len()), (365, 730, 730));
    let total: f32 = [&amber, &blue, &sand]
        .iter()
        .flat_map(|part| part.iter().map(|s| s.size.y))
        .sum();
    assert!((total / (365.0 * 24.0 * HOUR) - 1.0).abs() < 1e-4);
    for (day, solid) in year_2027().iter().zip(amber) {
        assert!((f64::from(solid.size.y / HOUR) * 3600.0 - day.daylight_secs).abs() < 1.0);
        assert!((f64::from(solid.base.y / HOUR) * 3600.0 - day.sunrise_local_secs).abs() < 1.0);
    }
    for pair in of(&scene, AMBER).windows(2) {
        let gap = (pair[1].base.x - pair[1].size.x / 2.0) - (pair[0].base.x + pair[0].size.x / 2.0);
        assert!(gap < 0.0 && gap > -0.01, "{gap}");
    }
}

#[test]
fn only_days_beside_a_step_have_side_walls() {
    let scene = film().scene(YEAR);
    let walls = of(&scene, AMBER).into_iter().filter(|s| s.sides);
    // 1 January, 27 and 28 March, 30 and 31 October, 31 December.
    assert_eq!(walls.count(), 6);
}

/// The marker is a measure with end pieces, wider than any day and in front of them.
#[test]
fn the_longest_and_shortest_day_are_marked_for_the_last_row() {
    let scene = film().scene(YEAR);
    let year = year_2027();
    let longest = year
        .iter()
        .max_by(|a, b| a.daylight_secs.total_cmp(&b.daylight_secs));
    let shortest = year
        .iter()
        .min_by(|a, b| a.daylight_secs.total_cmp(&b.daylight_secs));
    for (day, name) in [(longest, "21 June"), (shortest, "22 December")] {
        let day = day.unwrap();
        let column = of(&scene, AMBER)[day.day_of_year as usize - 1];
        let marker: Vec<&Solid> = of(&scene, RED)
            .into_iter()
            .filter(|s| (s.base.x - column.base.x).abs() < 0.01)
            .collect();
        let width = |s: &Solid| scene.view.bounds(s)[2] - scene.view.bounds(s)[0];
        let same = |a: f32, b: f32| (a - b).abs() < 1e-3;
        let bar = marker
            .iter()
            .find(|s| same(s.size.y, column.size.y))
            .unwrap();
        assert!(width(bar) >= 16.0 && same(bar.base.y, column.base.y));
        assert!(marker.iter().filter(|s| width(s) >= 60.0).count() == 2);
        let front = column.base.z + column.size.z / 2.0;
        assert!(marker.iter().all(|s| s.base.z - s.size.z / 2.0 >= front));
        let length = hours_and_minutes(day.daylight_secs);
        for part in [name, &length] {
            label(&scene, part);
        }
    }
    assert!(text(&scene).contains(&"14 h 58 min") && text(&scene).contains(&"9 h 23 min"));
}

#[test]
fn each_hour_has_a_tick_at_its_height() {
    let scene = film().scene(YEAR);
    let left = of(&scene, AMBER)[0];
    for hour in [0_u8, 6, 12, 18, 24] {
        let name = label(&scene, &format!("{hour}:00"));
        let tick = of(&scene, DARK)
            .into_iter()
            .map(|s| (s, scene.view.bounds(s)))
            .find(|(_, b)| ((b[1] + b[3]) / 2.0 - name.y).abs() < 2.0);
        let (solid, bounds) = tick.unwrap_or_else(|| panic!("{hour}"));
        assert!(bounds[2] - bounds[0] >= 20.0);
        assert!((solid.base.y + solid.size.y / 2.0 - f32::from(hour) * HOUR).abs() < 1e-3);
        assert!(name.bounds()[2] < bounds[0]);
        assert!(solid.base.x + solid.size.x / 2.0 <= left.base.x);
    }
}

#[test]
fn the_clock_changes_but_the_light_does_not_jump() {
    let scene = film().scene(CLOCK);
    for name in [
        "28 March",
        "clock +1 h",
        "31 October",
        "clock -1 h",
        "hours of light: no jump",
    ] {
        label(&scene, name);
    }
    // The low row in front: each column is as high as its daylight is long.
    let row: Vec<&Solid> = of(&scene, AMBER)
        .into_iter()
        .filter(|s| s.base.y == 0.0)
        .collect();
    assert_eq!(row.len(), 365);
    let most = row
        .windows(2)
        .map(|p| (p[1].size.y / p[0].size.y - 1.0).abs());
    assert!(most.fold(0.0, f32::max) < 0.005);
}

#[test]
fn at_the_end_of_the_first_act_height_is_hours_of_light() {
    let scene = film().scene(STILLS[5].0);
    assert!(of(&scene, SAND).is_empty() && of(&scene, BLUE).is_empty());
    let amber = of(&scene, AMBER);
    assert!(amber.iter().all(|s| s.base.y == 0.0));
    assert!((amber[171].size.y / amber[355].size.y - 1.594_53).abs() < 1e-3);
}

// Shapes

#[test]
fn no_shape_is_named_before_the_warning() {
    let film = film();
    for frame in (0..FRAMES).step_by(5).filter(|&f| f < shots()[6]) {
        for text in text(&film.scene(frame)) {
            assert!(
                !text.contains("like n") && !text.contains("O("),
                "{frame} {text}"
            );
        }
    }
    let warning = text(&film.scene(2_800)).join(" ");
    assert!(warning.contains("These curves only LOOK like"), "{warning}");
}

/// The gains after 22 December reach into January 2028, not back to January 2027.
#[test]
fn twice_the_days_after_the_shortest_day_give_almost_four_times_the_gain() {
    let (ten, twenty) = gains(12, 22);
    assert_eq!(minutes_and_seconds(ten), "3 min 27 s");
    assert_eq!(minutes_and_seconds(twenty), "12 min 59 s");
    assert!((twenty / ten - 3.76).abs() < 0.005, "{}", twenty / ten);
    let (ten, twenty) = gains(3, 8);
    assert!((twenty / ten - 2.0).abs() < 0.005, "{}", twenty / ten);
}

#[test]
fn twenty_columns_show_the_gain_to_scale() {
    let film = film();
    for (still, date, names) in [
        (
            7,
            (12, 22),
            [
                "Light gained after 22 December",
                "3 min 27 s",
                "12 min 59 s",
                "bends up, like n × n,",
            ],
        ),
        (
            8,
            (3, 8),
            [
                "Light gained after 8 March",
                "25 min 58 s",
                "51 min 56 s",
                "straight, like n",
            ],
        ),
    ] {
        let scene = film.scene(STILLS[still].0);
        let mut columns: Vec<&Solid> = scene.solids.iter().filter(|s| s.slope == 0.0).collect();
        columns.sort_by(|a, b| a.base.x.total_cmp(&b.base.x));
        assert_eq!(columns.len(), 20);
        let (ten, twenty) = gains(date.0, date.1);
        let ratio = f64::from(columns[19].size.y / columns[9].size.y);
        assert!((ratio - twenty / ten).abs() < 1e-3);
        assert!(columns[9].color == RED && columns[19].color == RED);
        for name in names {
            label(&scene, name);
        }
    }
    // The straight edge lies on the tops.
    let scene = film.scene(STILLS[8].0);
    let edge = scene.solids.iter().find(|s| s.slope != 0.0).unwrap();
    for column in scene.solids.iter().filter(|s| s.slope == 0.0) {
        let under = edge.base.y + edge.slope * (column.base.x - edge.base.x);
        assert!(
            (under - column.size.y).abs() < 0.05,
            "{under} {}",
            column.size.y
        );
    }
}

#[test]
fn the_year_has_a_limit_and_a_program_has_none() {
    let scene = film().scene(STILLS[9].0);
    label(&scene, "limit: 14 h 58 min");
    label(&scene, "a program has no such limit");
    let highest = of(&scene, AMBER)
        .iter()
        .map(|s| s.size.y)
        .fold(0.0, f32::max);
    assert!((of(&scene, DARK)[0].base.y - highest).abs() < 1e-3);
    assert!(scene.view.bounds(of(&scene, RED)[0])[1] < 0.0);
}

// Code

#[test]
fn the_recorded_counts_are_the_measured_counts() {
    for (n, recorded) in SIZES.into_iter().zip(RECORDED_COUNTS) {
        assert_eq!(operation_counts(n, 100_000).map(Count::value), recorded);
    }
}

#[test]
fn code_on_screen_is_the_line_that_does_the_work() {
    assert_eq!(EXCERPTS[0], "days.get(index)");
    assert!(EXCERPTS[1].starts_with("for (i, day) in "));
    assert_eq!(EXCERPTS[2].lines().count(), 2);
    let film = film();
    for (still, code) in [11, 13, 15].into_iter().zip(EXCERPTS) {
        assert!(!code.contains("ops"), "{code}");
        let scene = film.scene(STILLS[still].0);
        let shown: Vec<&str> = (scene.labels.iter())
            .filter(|l| l.mono)
            .map(|l| l.text.as_str())
            .collect();
        assert_eq!(shown.join("\n"), code);
        label(&scene, "Rust");
    }
}

#[test]
fn every_count_on_screen_is_the_recorded_one() {
    for (size, counts) in RECORDED_COUNTS.iter().enumerate() {
        let film = Film::new(size);
        for (still, name, count) in [
            (11, "record read, measured", counts[0]),
            (12, "comparisons, measured", counts[1]),
            (13, "visited, measured", counts[2]),
            (14, "comparisons, measured", counts[3]),
            (16, "pairs, measured", counts[4]),
        ] {
            let scene = film.scene(STILLS[still].0);
            label(&scene, name);
            label(&scene, &grouped(count));
        }
    }
    let growth = film().scene(STILLS[19].0);
    label(&growth, &grouped(RECORDED_COUNTS[4][2]));
    label(&growth, &grouped(RECORDED_COUNTS[4][3]));
}

#[test]
fn the_search_cuts_where_the_real_search_looks() {
    for (size, n) in SIZES.into_iter().enumerate() {
        let samples = RisingDaylight::new(spring_samples(n)).unwrap();
        let found = first_day_above_12h(&samples, &mut 0).unwrap();
        let (cuts, rest) = search_path(n);
        assert_eq!(cuts.len() as u64, RECORDED_COUNTS[size][1]);
        assert_eq!(rest, found);
        let thrown: usize = cuts.iter().map(|&(from, to)| to - from).sum();
        assert_eq!(thrown, n);
    }
    let real = RisingDaylight::new(valencia_big_o::complexity_bench::spring_days()).unwrap();
    let mut ops = 0;
    first_day_above_12h(&real, &mut ops);
    assert_eq!((real.samples().len(), ops), (172, 7));
    label(
        &film().scene(STILLS[12].0),
        "real days, 1 January to 21 June: 172 days, 7 (at most 8), measured",
    );
}

#[test]
fn sorting_brings_the_columns_into_order() {
    let film = film();
    let heights = |frame| {
        let scene = film.scene(frame);
        let mut bars: Vec<(f32, f32)> = of(&scene, SAND)
            .iter()
            .map(|s| (s.base.x, s.size.y))
            .collect();
        bars.sort_by(|a, b| a.0.total_cmp(&b.0));
        bars.into_iter().map(|b| b.1).collect::<Vec<f32>>()
    };
    let (first, last) = (heights(7_800), heights(STILLS[14].0));
    assert_eq!((first.len(), last.len()), (SHOWN, SHOWN));
    assert!(!first.is_sorted() && last.is_sorted());
}

/// The sorted columns are not amounts: they say what their height means, and a
/// line keeps them apart from the towers, which are amounts.
#[test]
fn the_sorted_columns_cannot_be_taken_for_amounts() {
    let scene = film().scene(7_800);
    label(&scene, "taller = later sunset");
    let line = scene.view.bounds(of(&scene, DARK)[0]);
    for bar in of(&scene, SAND) {
        assert!(scene.view.bounds(bar)[2] + 30.0 < line[0]);
    }
    for color in [RED, BLUE] {
        assert!(scene.view.bounds(of(&scene, color)[0])[0] > line[2] + 30.0);
    }
}

#[test]
fn towers_share_one_linear_scale() {
    for (size, [_, _, scan, sort, pairs]) in RECORDED_COUNTS.into_iter().enumerate() {
        let film = Film::new(size);
        let height = |still: usize, color| {
            let scene = film.scene(STILLS[still].0);
            f64::from(of(&scene, color)[0].size.y)
        };
        let ratio = height(14, RED) / height(14, BLUE);
        assert!((ratio / (sort as f64 / scan as f64) - 1.0).abs() < 1e-4);
        let ratio = height(16, AMBER) / height(16, BLUE);
        assert!((ratio / (sort as f64 / scan as f64) - 1.0).abs() < 1e-4);
        // The tower of the pairs is true to scale, or it leaves the picture.
        let scene = film.scene(STILLS[16].0);
        let ratio = height(16, RED) / height(16, BLUE);
        let exact = (ratio / (pairs as f64 / scan as f64) - 1.0).abs() < 1e-4;
        assert!(exact || scene.view.bounds(of(&scene, RED)[0])[1] < 0.0);
    }
    let scene = film().scene(STILLS[14].0);
    label(&scene, "17×");
}

#[test]
fn the_time_of_all_pairs_is_the_recorded_one() {
    assert!(BENCHMARK.contains("\"median_ns\":3904"));
    let text = "3.9 s on one desktop computer";
    label(&film().scene(STILLS[16].0), text);
    for size in 0..FILM {
        let scene = Film::new(size).scene(STILLS[16].0);
        assert!(scene.labels.iter().all(|l| l.text != text));
    }
}

/// A triangle without the diagonal: of k × k cells, k (k - 1) / 2 stay.
#[test]
fn the_area_of_the_triangle_is_the_number_of_pairs() {
    let film = film();
    for still in [15, 18] {
        let scene = film.scene(STILLS[still].0);
        let steps = of(&scene, RED);
        let big: Vec<&&Solid> = steps.iter().filter(|s| s.size.x > 0.2).collect();
        let k = big.len() as f32 + 1.0;
        let cell = big[0].size.y;
        let cells: f32 = big.iter().map(|s| s.size.y / cell).sum();
        assert!((cells - k * (k - 1.0) / 2.0).abs() < 0.01, "{cells} {k}");
        assert!((big[0].size.x / cell - 1.0).abs() < 0.03);
        assert!(of(&scene, SAND).is_empty());
    }
    // 1,000 and 10,000 records on one scale: 100 times the area.
    let scene = film.scene(STILLS[15].0);
    let area = |small: bool| {
        let steps = of(&scene, RED)
            .into_iter()
            .filter(|s| (s.size.x <= 0.2) == small);
        steps.map(|s| s.size.x * s.size.y).sum::<f32>()
    };
    assert!((area(false) / area(true) - 100.0).abs() < 3.0);
    for name in ["49,995,000", "499,500 pairs, measured"] {
        label(&scene, name);
    }
}

// Soccer

#[test]
fn blocks_have_the_volume_of_their_matches() {
    let film = film();
    let volume = |s: &Solid| f64::from(s.size.x) * f64::from(s.size.y) * f64::from(s.size.z);
    let scene = film.scene(STILLS[0].0);
    let ratio = volume(of(&scene, SAND)[0]) / volume(of(&scene, RED)[0]);
    assert!((ratio - 25_979.0 / 380.0).abs() < 0.01, "{ratio}");
    let scene = film.scene(STILLS[17].0);
    let ratio = volume(of(&scene, BLUE)[0]) / volume(of(&scene, RED)[0]);
    assert!((ratio - 25_979.0 / 380.0).abs() < 0.01, "{ratio}");
    label(&scene, "reads, calculated");
    label(&film.scene(STILLS[18].0), "337,441,231");
    label(&film.scene(STILLS[18].0), "pairs, calculated");
}

#[test]
fn the_last_picture_compares_five_kinds_of_growth_on_one_scale() {
    let scene = film().scene(STILLS[19].0);
    for name in [
        "1",
        "log n",
        "n",
        "n log n",
        "all pairs",
        "too small to draw",
    ] {
        label(&scene, name);
    }
    let mut solids: Vec<&Solid> = scene.solids.iter().collect();
    solids.sort_by(|a, b| a.base.x.total_cmp(&b.base.x));
    let [one, log, n, n_log_n, pairs] = solids[..] else {
        panic!("{}", solids.len())
    };
    assert!((n_log_n.size.y / n.size.y - 17.246_63).abs() < 0.001);
    for tiny in [one, log] {
        let [_, top, _, bottom] = scene.view.bounds(&Solid {
            size: tiny.size * Vec3::new(1.0, 1.0, 0.0),
            ..*tiny
        });
        assert!((bottom - top - 6.0).abs() < 1.0, "{}", bottom - top);
    }
    assert!(scene.view.bounds(pairs)[1] < 0.0);
}

/// Each half that the search throws away can be seen as a piece of its own.
#[test]
fn the_halves_of_the_search_stand_apart() {
    let scene = film().scene(STILLS[12].0);
    let mut pieces: Vec<[f32; 4]> = of(&scene, SAND)
        .iter()
        .map(|s| {
            let front = s.base + Vec3::Z * s.size.z / 2.0;
            let size = s.size * Vec3::new(1.0, 1.0, 0.0);
            scene.view.bounds(&Solid::new(front, size, SAND))
        })
        .filter(|b| b[2] - b[0] > 20.0)
        .collect();
    pieces.sort_by(|a, b| a[0].total_cmp(&b[0]));
    assert!(pieces.len() >= 5, "{}", pieces.len());
    for pair in pieces.windows(2) {
        assert!(pair[1][0] - pair[0][2] >= 4.0, "{pair:?}");
    }
}

/// Blocks and triangles show a side: they are solid, not flat.
#[test]
fn blocks_and_triangles_show_their_depth() {
    let film = film();
    for (still, color) in [(0, SAND), (15, RED), (17, BLUE), (18, RED)] {
        let scene = film.scene(STILLS[still].0);
        let sides = (0..WIDTH as usize / 4).filter(|i| {
            (1..27).any(|row| {
                let here = behind(&scene, *i as f32 * 4.0, row as f32 * 40.0);
                here == Some((color, 0))
            })
        });
        assert!(sides.count() * 4 >= 40, "{still}");
    }
}

#[test]
fn the_months_stand_in_order() {
    let scene = film().scene(YEAR);
    let mut months: Vec<(f32, &str)> = (scene.labels.iter())
        .filter(|l| l.text.len() == 3)
        .map(|l| (l.x, l.text.as_str()))
        .collect();
    months.sort_by(|a, b| a.0.total_cmp(&b.0));
    let names: Vec<&str> = months.iter().map(|m| m.1).collect();
    let order = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec";
    assert_eq!(names.join(" "), order);
}

/// The year stands square to the camera when its lengths are read.
#[test]
fn the_camera_has_arrived_in_the_still_moment() {
    let eye = film().scene(STILLS[3].0).view.eye;
    assert!(eye.x.abs() < 0.001, "{eye}");
}

/// A page with nothing but its title looks like a fault.
#[test]
fn no_page_is_empty_for_more_than_half_a_second() {
    let film = film();
    let empty = |frame: &u32| {
        let scene = film.scene(*frame);
        let tall = |s: &&Solid| {
            let [left, top, right, bottom] = scene.view.bounds(s);
            bottom - top >= 100.0 && right > 0.0 && left < WIDTH
        };
        scene.solids.iter().filter(tall).count() == 0
    };
    let bad: Vec<u32> = (0..FRAMES).step_by(15).filter(empty).collect();
    assert!(bad.windows(2).all(|w| w[1] - w[0] > 15), "{bad:?}");
}

/// Nine days stand when the picture begins; the tenth comes with its number.
#[test]
fn the_first_columns_stand_from_the_first_frame() {
    let film = film();
    for shot in [7, 8] {
        let first = film.scene(shots()[shot - 1]);
        assert_eq!(first.solids.len(), 9);
        assert!(of(&first, RED).is_empty());
    }
}

/// The plate keeps the sweep away from the letters, and is there from the start.
#[test]
fn the_large_block_carries_its_number_from_the_first_frame() {
    let film = film();
    for frame in [shots()[16], STILLS[17].0] {
        let scene = film.scene(frame);
        for text in ["25,979", "matches"] {
            let on_plate = |l: &&Label| {
                let b = l.bounds();
                l.text == text && backgrounds(&scene, b) == [Some((WHITE, 2))]
            };
            assert_eq!(scene.labels.iter().filter(on_plate).count(), 1, "{text}");
        }
    }
}

/// Every fixed name on the screen, so that none can change without a red test.
#[test]
fn the_names_of_the_data_are_on_the_screen() {
    let film = film();
    let first = film.scene(STILLS[0].0);
    for name in ["380", "one season", "25,979", "matches", "eleven leagues"] {
        label(&first, name);
    }
}
