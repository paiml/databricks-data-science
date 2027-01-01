//! What the controls of the page do, without a browser.

use valencia_big_o::controls::*;

#[test]
fn keys_move_through_the_film() {
    let at = |key, shift, frame| key_action(key, shift, frame);
    assert_eq!(at(" ", false, 7), Some(Action::PlayOrPause));
    assert_eq!(at("ArrowRight", false, 1_000), Some(Action::Show(1_300)));
    assert_eq!(at("ArrowLeft", false, 1_000), Some(Action::Show(700)));
    assert_eq!(at("ArrowRight", true, 1_000), Some(Action::Show(1_001)));
    assert_eq!(at("ArrowLeft", true, 1_000), Some(Action::Show(999)));
    assert_eq!(at("ArrowLeft", false, 100), Some(Action::Show(0)));
    assert_eq!(at("ArrowRight", false, 10_790), Some(Action::Show(10_799)));
    assert_eq!(at("Home", false, 500), Some(Action::Show(0)));
    assert_eq!(at("End", false, 500), Some(Action::Show(10_799)));
    for (key, frame) in [("1", 0), ("2", 2_700), ("3", 5_700), ("4", 9_600)] {
        assert_eq!(at(key, false, 500), Some(Action::Show(frame)));
    }
    for key in ["5", "0", "a", "Tab", "Enter", ""] {
        assert_eq!(at(key, false, 500), None, "{key}");
    }
}

#[test]
fn time_is_written_in_minutes_and_seconds() {
    assert_eq!(clock(0), "0:00");
    assert_eq!(clock(3_659), "1:00");
    assert_eq!(clock(10_799), "2:59");
}

#[test]
fn playing_follows_the_clock_and_stops_at_the_end() {
    assert_eq!(frame_after(100, 0.0), 100);
    assert_eq!(frame_after(100, 1_000.0), 160);
    assert_eq!(frame_after(10_000, 60_000.0), 10_799);
}

#[test]
fn the_picture_keeps_its_shape_and_uses_real_pixels() {
    assert_eq!(picture_size(1_920.0, 1.0), (1_920, 1_080));
    assert_eq!(picture_size(390.0, 3.0), (1_170, 658));
    assert_eq!(picture_size(5_000.0, 2.0), (3_840, 2_160));
    assert_eq!(picture_size(0.0, 1.0), (320, 180));
}

#[test]
fn the_number_of_records_matters_only_in_the_code_act() {
    for (frame, works) in [
        (0, false),
        (5_699, false),
        (5_700, true),
        (9_599, true),
        (9_600, false),
    ] {
        assert_eq!(size_works(frame), works, "{frame}");
    }
}

#[test]
fn without_graphics_there_is_still_a_table() {
    let table = counts_table();
    assert_eq!(table.lines().count(), 6);
    assert!(table.contains("O(n log n)") && table.contains("4,999,950,000"));
}
