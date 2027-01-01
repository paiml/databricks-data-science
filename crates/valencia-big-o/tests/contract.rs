//! The build script reads the contract, and the code refuses what the contract forbids.

use valencia_big_o::complexity_bench::*;
use valencia_big_o::solar_ephemeris::days_from_2027;

#[path = "../build.rs"]
#[allow(dead_code)]
mod build_script;

const CONTRACT: &str = include_str!("../../../contracts/valencia-big-o-v1.yaml");
const SOURCE: &str = include_str!("../src/complexity_bench.rs");

fn text_of(id: &str) -> String {
    let found = build_script::preconditions(CONTRACT);
    found.into_iter().find(|(name, _)| name == id).unwrap().1
}

#[test]
fn build_script_finds_every_precondition_and_nothing_else() {
    let yaml = "a:\n  preconditions:\n    - \"ONE: first: rule\"\n    - \"TWO: second\"\n  \
                postconditions:\n    - \"NOT: this\"\nb:\n  preconditions:\n    - \"THREE: third\"\n";
    let pairs = build_script::preconditions(yaml);
    let expected = [
        ("ONE", "first: rule"),
        ("TWO", "second"),
        ("THREE", "third"),
    ];
    assert_eq!(pairs, expected.map(|(a, b)| (a.to_string(), b.to_string())));
    assert!(build_script::preconditions("postconditions:\n  - \"A: b\"\n").is_empty());
}

#[test]
#[should_panic(expected = "NAME: text")]
fn build_script_refuses_a_precondition_without_a_name() {
    build_script::preconditions("preconditions:\n  - \"no name here\"\n");
}

#[test]
fn unsorted_samples_are_refused_with_the_sentence_of_the_contract() {
    let mut samples = spring_samples(10);
    samples.swap(3, 4);
    assert_eq!(RisingDaylight::new(samples).unwrap_err(), text_of("RISING"));
}

#[test]
fn a_single_record_is_refused_with_the_sentence_of_the_contract() {
    let error = closest_daylight_pair(&days_from_2027(1), &mut 0).unwrap_err();
    assert_eq!(error, text_of("TWO_RECORDS"));
}

#[test]
fn a_day_without_a_number_is_refused_with_the_sentence_of_the_contract() {
    for bad in [f64::NAN, f64::INFINITY] {
        let mut days = days_from_2027(3);
        days[1].daylight_secs = bad;
        let error = closest_daylight_pair(&days, &mut 0).unwrap_err();
        assert_eq!(error, text_of("FINITE"));
    }
}

/// A precondition that the code never looks at is a promise nobody keeps.
#[test]
fn every_precondition_of_the_contract_is_checked_in_the_code() {
    let all = build_script::preconditions(CONTRACT);
    assert_eq!(all.len(), 3);
    for (name, _) in all {
        assert!(SOURCE.contains(&format!("env!(\"PRE_{name}\")")), "{name}");
    }
}

#[test]
fn the_build_cuts_the_code_on_screen_out_of_the_source() {
    let source = "fn a() {\n    for x in y {\n        for z in x {\n            go(x);\n";
    let cut = |from, to| build_script::cut(source, from, to);
    assert_eq!(cut("for x", "x {"), "for x in y {\n    for z in x {");
    assert_eq!(cut("go(", ")"), "go(x)");
}

#[test]
#[should_panic(expected = "once")]
fn the_build_stops_when_a_piece_of_code_is_not_unique() {
    build_script::cut("go(x);\ngo(x);\n", "go(", ")");
}
