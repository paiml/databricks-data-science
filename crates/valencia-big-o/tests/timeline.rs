//! The film clock: time is frame / 60, and nothing moves or cuts inside a still moment.

use valencia_big_o::timeline::*;

#[test]
fn time_is_the_frame_number_over_sixty() {
    assert_eq!(FRAMES, 10_800);
    assert_eq!(seconds(0), 0.0);
    assert_eq!(seconds(1), 1.0 / 60.0);
    assert_eq!(seconds(7_800), 130.0);
    assert_eq!(seconds(FRAMES), 180.0);
}

#[test]
fn acts_start_at_their_frames() {
    for (frame, act) in [
        (0, 0),
        (2_699, 0),
        (2_700, 1),
        (5_699, 1),
        (5_700, 2),
        (9_599, 2),
        (9_600, 3),
        (10_799, 3),
    ] {
        assert_eq!(act_at(frame), act, "{frame}");
    }
}

#[test]
fn there_are_enough_still_moments_in_order() {
    assert!(STILLS.len() >= 10);
    assert!(STILLS.iter().all(|(start, end)| end - start >= 45));
    assert!(STILLS.windows(2).all(|p| p[0].1 < p[1].0));
    assert_eq!(STILLS[STILLS.len() - 1].1, FRAMES);
}

/// A cut is the first frame after a still moment, so it cannot lie inside one.
#[test]
fn no_picture_starts_inside_a_still_moment() {
    let shots = shots();
    assert_eq!(shots.len(), 19);
    assert_eq!((shots[0], shots[3]), (0, 1_887));
    assert!(shots.is_sorted_by(|a, b| a < b));
    for &shot in &shots {
        let inside = STILLS
            .iter()
            .any(|&(start, end)| (start..end).contains(&shot));
        assert!(!inside, "{shot}");
    }
    for act in ACTS {
        assert!(shots.contains(&act), "{act}");
    }
}

#[test]
fn motion_stops_in_every_still_moment_and_only_there() {
    let motion = Motion::new();
    for (start, end) in STILLS {
        let first = motion.at(start);
        // The same bits, so that the pictures are the same bits.
        assert!((start..end).all(|f| motion.at(f) == first), "{start}");
    }
    for frame in 1..FRAMES {
        let still = STILLS.iter().any(|&(a, b)| a < frame && frame <= b);
        assert_eq!(motion.at(frame) > motion.at(frame - 1), !still, "{frame}");
    }
}

#[test]
fn motion_slows_down_gently_before_a_still_moment() {
    let (start, end) = STILLS[3];
    assert_eq!(speed(start - 48), 1.0);
    assert!((speed(start - 24) - 0.5).abs() < 1e-9);
    assert!(speed(start - 3) < 0.02);
    assert_eq!(speed(start + 9), 0.0);
    assert!((speed(end + 24) - 0.5).abs() < 1e-9);
}

/// A movement is named by the still moments around it, never by a time.
#[test]
fn a_movement_runs_from_one_still_moment_to_another() {
    let motion = Motion::new();
    let at = |frame| motion.progress(2, 4, frame);
    assert_eq!(at(0), 0.0);
    assert_eq!(at(STILLS[2].1), 0.0);
    assert!(at(1_400) > 0.0 && at(1_400) < at(1_700));
    assert_eq!(at(STILLS[3].0), at(STILLS[3].1));
    assert_eq!(at(STILLS[4].0), 1.0);
    assert_eq!(at(FRAMES - 1), 1.0);
}

#[test]
fn the_opening_runs_to_the_first_still_moment() {
    let motion = Motion::new();
    assert_eq!(motion.opening(0), 0.0);
    assert!(motion.opening(300) > 0.3 && motion.opening(300) < 0.6);
    assert_eq!(motion.opening(STILLS[0].0), 1.0);
}
