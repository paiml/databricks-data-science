//! The camera and the words of the pictures.

use glam::Vec3;
use valencia_big_o::layout::*;

#[test]
fn projection_puts_the_target_in_the_middle_and_up_is_up() {
    let view = View {
        eye: Vec3::new(3.0, 9.0, 40.0),
        target: Vec3::new(1.0, 7.0, 0.0),
        angle: 30.0,
    };
    let middle = view.project(view.target);
    assert!((middle.x - 960.0).abs() < 0.01 && (middle.y - 540.0).abs() < 0.01);
    assert!(view.project(view.target + Vec3::Y).y < middle.y);
    assert!(view.project(view.target + Vec3::X).x > middle.x);
}

#[test]
fn a_sloping_solid_is_higher_at_its_right_end() {
    let solid = Solid {
        slope: 0.5,
        ..Solid::new(Vec3::ZERO, Vec3::new(4.0, 1.0, 1.0), RED)
    };
    let corners = solid.corners();
    let low = corners.iter().map(|c| c.y).fold(f32::MAX, f32::min);
    let high = corners.iter().map(|c| c.y).fold(f32::MIN, f32::max);
    assert_eq!((low, high), (-1.0, 2.0));
}

#[test]
fn bounds_of_a_label_follow_its_alignment() {
    let at = |align| Label::new("abc", 50.0, 500.0, 300.0, align).bounds();
    let width = at(Align::Left)[2] - 500.0;
    assert_eq!(at(Align::Left)[0], 500.0);
    assert_eq!(at(Align::Right), [500.0 - width, 270.0, 500.0, 330.0]);
    assert!((at(Align::Middle)[0] - (500.0 - width / 2.0)).abs() < 1e-3);
    // Every letter of the code font is 0.6 em wide.
    assert!((Label::code("a b", 50.0, 0.0, 0.0).width() - 90.0).abs() < 1e-3);
}

#[test]
fn large_numbers_are_grouped() {
    assert_eq!(grouped(0), "0");
    assert_eq!(grouped(999), "999");
    assert_eq!(grouped(4_999_950_000), "4,999,950,000");
}

#[test]
fn ratios_have_one_digit_after_the_point_only_when_small() {
    assert_eq!(times(25, 10), "2.5");
    assert_eq!(times(49_950, 1_000), "50");
    assert_eq!(times(1_724_663, 100_000), "17");
    assert_eq!(times(4_999_950_000, 100_000), "50,000");
}

/// One rule for every length of time on screen: to the nearest unit shown.
#[test]
fn lengths_of_time_are_rounded_to_the_nearest_unit() {
    assert_eq!(hours_and_minutes(33_774.9), "9 h 23 min");
    assert_eq!(hours_and_minutes(53_854.0), "14 h 58 min");
    assert_eq!(hours_and_minutes(3_599.0), "1 h 0 min");
    assert_eq!(minutes_and_seconds(207.01), "3 min 27 s");
    assert_eq!(minutes_and_seconds(778.66), "12 min 59 s");
}
