//! The matches of the learner: one season and eleven leagues.

use glam::Vec3;

use super::code::triangle;
use super::{amount, big_o, phase, stage, titled};
use crate::complexity_bench::pair_count;
use crate::layout::{grouped, Align, Label, Scene, Solid, BLUE, RED, SAND, WHITE};

const SEASON: u64 = 380;
const LEAGUES: u64 = 25_979;
/// The camera stands to the left of the blocks, so that their sides show.
const TURN: f32 = -14.0;
/// Side of the block of one season.
const SIDE: f32 = 3.3;

/// Side of a block of `matches`: the volume is the number.
fn side(matches: f32) -> f32 {
    SIDE * (matches / SEASON as f32).cbrt()
}

fn blocks(scene: &mut Scene, matches: f32) {
    let red = Solid::standing(-13.1, 3.0, Vec3::splat(SIDE), RED);
    let size = Vec3::splat(side(matches));
    let sand = Solid::standing(-0.2, 3.0, size, SAND);
    let [left, top, right, _] = scene.view.bounds(&red);
    let middle = (left + right) / 2.0;
    let name = |text: String, px, y| Label::new(text, px, middle, top - y, Align::Middle);
    scene.labels.push(name(grouped(SEASON), 104.0, 216.0));
    scene.labels.push(name("matches".into(), 48.0, 120.0));
    scene.labels.push(name("one season".into(), 48.0, 58.0));
    scene.solids.extend([red, sand]);
}

/// 0:00. The data grows from one season to eleven leagues.
pub fn seasons(p: f32) -> Scene {
    let mut scene = titled(stage(TURN), "More data, more work");
    let grown = phase(p, 0.1, 0.8);
    let matches = SEASON as f32 + (LEAGUES - SEASON) as f32 * grown;
    blocks(&mut scene, matches);
    if grown == 1.0 {
        let x = 1_370.0;
        scene
            .labels
            .extend(amount(&grouped(LEAGUES), "matches", x, 520.0, Align::Left));
        scene
            .labels
            .push(Label::new("eleven leagues", 48.0, x, 680.0, Align::Left));
    }
    scene
}

/// A white plate on the large block, with its number: the sweep passes behind it.
fn plate(scene: &mut Scene) {
    let block = scene.solids[1];
    let front = block.base.z + block.size.z / 2.0;
    let size = Vec3::new(8.6, 4.4, 0.1);
    let mut plate = Solid::standing(block.base.x, front + size.z, size, WHITE);
    plate.base.y = block.size.y * 0.42;
    let [left, top, right, bottom] = scene.view.bounds(&plate);
    let (x, y) = ((left + right) / 2.0, (top + bottom) / 2.0);
    for (text, px, y) in [
        (grouped(LEAGUES), 104.0, y - 34.0),
        ("matches".into(), 48.0, y + 62.0),
    ] {
        scene.labels.push(Label::new(text, px, x, y, Align::Middle));
    }
    scene.solids.push(plate);
}

/// 2:40. Reading each match once.
pub fn read_once(p: f32) -> Scene {
    let mut scene = titled(stage(TURN), "Read each match once");
    blocks(&mut scene, LEAGUES as f32);
    plate(&mut scene);
    let read = phase(p, 0.3, 0.85);
    let sand = scene.solids[1];
    scene.solids.remove(1);
    let left = sand.base.x - sand.size.x / 2.0;
    for (from, to, color) in [(0.0, read, BLUE), (read, 1.0, SAND)] {
        if to > from {
            let mut part = Solid { color, ..sand };
            part.size.x = sand.size.x * (to - from);
            part.base.x = left + sand.size.x * (from + to) / 2.0;
            scene.solids.push(part);
        }
    }
    if read == 1.0 {
        let text = amount(
            &grouped(LEAGUES),
            "reads, calculated",
            1_370.0,
            520.0,
            Align::Left,
        );
        scene.labels.extend(text);
        scene.labels.push(big_o("O(n)"));
    }
    scene
}

/// 2:50. Comparing each match with every other.
pub fn pairs(p: f32) -> Scene {
    let mut scene = titled(stage(16.0), "Compare every two matches");
    let built = 0.5 + 0.5 * phase(p, 0.0, 0.6);
    scene.solids = triangle(-17.3, 15.3, built);
    if p > 0.62 {
        let count = grouped(pair_count(LEAGUES));
        scene.labels.extend(amount(
            &count,
            "pairs, calculated",
            1_000.0,
            400.0,
            Align::Left,
        ));
        scene.labels.push(Label::new(
            "n × (n - 1) / 2",
            64.0,
            1_000.0,
            610.0,
            Align::Left,
        ));
        scene.labels.push(big_o("O(n²)"));
    }
    scene
}
