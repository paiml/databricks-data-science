//! Text and JSON output: rounding, labels, and the same bytes on every run.

use std::process::Command;

use valencia_big_o::report::*;
use valencia_big_o::solar_ephemeris::Date;

#[test]
fn rounding_is_fixed_and_has_no_negative_zero() {
    assert_eq!(fixed(1.26, 1), "1.3");
    assert_eq!(fixed(-1.26, 1), "-1.3");
    assert_eq!(fixed(-0.04, 1), "0.0");
    assert_eq!(fixed(-0.0, 0), "0");
}

#[test]
fn clock_and_date_have_fixed_width() {
    assert_eq!(clock(63_456.4), "17:37:36");
    assert_eq!(clock(3_599.6), "01:00:00");
    let date = Date {
        year: 2027,
        month: 3,
        day: 8,
    };
    assert_eq!(iso(date), "2027-03-08");
}

#[test]
fn year_table_has_one_row_per_day() {
    let table = year_table();
    assert_eq!(table.lines().count(), 366);
    let row = table.lines().find(|l| l.starts_with("2027-12-07")).unwrap();
    assert_eq!(
        row,
        "2027-12-07  07:37:57  08:07:57  12:52:52  17:37:36  18:07:36  09:29:39   -56.05"
    );
}

#[test]
fn calculated_counts_carry_their_label() {
    let table = scaling_table(1_000);
    let rows: Vec<&str> = table.lines().collect();
    assert_eq!(rows.len(), 6);
    assert!(rows[5].ends_with("4999950000  (calculated, not run: n = 10000, 100000)"));
    assert_eq!(table.matches("calculated").count(), 1);

    let json = data_json(1_000);
    assert!(json.contains("\"n\":1000,\"operations\":499500,\"source\":\"measured\""));
    assert!(json.contains("\"n\":10000,\"operations\":49995000,\"source\":\"calculated\""));
    assert!(json.contains("\"n\":100000,\"operations\":4999950000,\"source\":\"calculated\""));
}

/// The committed file is what this code writes, byte for byte. If only the
/// `rank_by_sunset` counts differ, a new compiler brought a new sort: export again.
#[test]
fn committed_data_file_is_reproduced() {
    let committed = include_str!("../data/valencia-2027.json");
    let json = data_json(100_000);
    assert!(json == committed, "data/valencia-2027.json is out of date");
    assert_eq!(json.matches("\"date\":").count(), 365);
    assert_eq!(json.matches("\"source\":\"measured\"").count(), 25);
}

#[test]
fn facts_name_the_computed_anchors() {
    let text = facts();
    for (name, date) in [
        ("shortest day", "2027-12-22"),
        ("longest day", "2027-06-21"),
        ("earliest sunset", "2027-12-07"),
        ("latest sunset", "2027-06-28"),
        ("latest sunrise", "2027-10-30"),
        ("latest solar noon", "2027-07-26"),
        ("largest gain", "2027-03-19"),
        ("largest loss", "2027-09-25"),
        ("largest gain forward", "2027-03-18"),
        ("largest loss forward", "2027-09-24"),
    ] {
        let start = format!("{name:<22}{date}");
        assert!(text.lines().any(|l| l.starts_with(&start)), "{start}");
    }
    assert!(text.contains(
        "month  6  delta 68.9 to -29.5  forward 65.9 to -32.9  first to last day 9.3 min"
    ));
    for line in [
        "doubling from the shortest day: 10 days 3.45 min, 20 days 12.98 min, ratio 3.76",
        "doubling from 1 February: 10 days 22.17 min, 20 days 46.23 min, ratio 2.09",
        "doubling from 8 March: 10 days 25.96 min, 20 days 51.94 min, ratio 2.00",
        "doubling from 1 May: 10 days 21.00 min, 20 days 39.00 min, ratio 1.86",
        "first_day_above_12h on the 172 real spring days: 7 comparisons",
        "380 matches: 72010 pairs (calculated)",
        "25979 matches: 337441231 pairs (calculated)",
    ] {
        assert!(text.lines().any(|l| l == line), "{line}");
    }
    assert!(text.contains("closest_daylight_pair returns 2027-12-21 and 2027-12-22, 0.409 s apart"));
}

#[test]
fn command_line_reports_success_and_failure() {
    let run = |args: &[&str]| {
        Command::new(env!("CARGO_BIN_EXE_valencia-big-o"))
            .args(args)
            .output()
            .unwrap()
    };
    let year = run(&["year"]);
    assert!(year.status.success());
    assert_eq!(String::from_utf8(year.stdout).unwrap(), year_table());
    assert_eq!(String::from_utf8(run(&["facts"]).stdout).unwrap(), facts());
    let scaling = run(&["scaling", "1000"]);
    assert_eq!(
        String::from_utf8(scaling.stdout).unwrap(),
        scaling_table(1_000)
    );
    for wrong in [
        &[][..],
        &["scaling", "many"],
        &["export"],
        &["scaling", "10", "20"],
        &["export", "/nonexistent/file"],
    ] {
        let output = run(wrong);
        assert!(!output.status.success(), "{wrong:?}");
        assert!(!output.stderr.is_empty());
    }
}

/// The benchmark of two small sizes: real times, the right counts, and a date.
#[test]
fn bench_writes_times_and_counts() {
    let path = std::env::temp_dir().join(format!("valencia-bench-{}.json", std::process::id()));
    let output = Command::new(env!("CARGO_BIN_EXE_valencia-big-o"))
        .args(["bench", path.to_str().unwrap(), "100"])
        .output()
        .unwrap();
    assert!(output.status.success());
    let json = std::fs::read_to_string(&path).unwrap();
    std::fs::remove_file(&path).unwrap();
    let rows: Vec<&str> = json.lines().filter(|l| l.contains("\"n\":")).collect();
    assert_eq!(rows.len(), 10);
    let number = |row: &str, name: &str| -> f64 {
        let (_, rest) = row.split_once(&format!("\"{name}\":")).unwrap();
        let end = rest.find([',', '}']).unwrap();
        rest[..end].parse().unwrap()
    };
    let counts: Vec<u64> = (rows.iter())
        .map(|row| number(row, "operations") as u64)
        .collect();
    assert_eq!(counts, [1, 4, 10, 25, 45, 1, 6, 100, 652, 4_950]);
    for row in &rows {
        let (min, median) = (number(row, "min_ns"), number(row, "median_ns"));
        assert!(0.0 < min && min <= median && median < 1e9, "{row}");
        assert_eq!(number(row, "rounds"), 15.0);
    }
    assert!(json.contains("\"date_utc\": \"20") && json.contains("rustc 1."));
}

#[test]
fn long_counts_announce_themselves_on_the_error_output() {
    let run = |args: &[&str]| {
        let program = env!("CARGO_BIN_EXE_valencia-big-o");
        let output = Command::new(program).args(args).output();
        String::from_utf8(output.unwrap().stderr).unwrap()
    };
    assert_eq!(run(&["scaling", "1000"]), "");
    // Without a size the largest one runs.
    let line = run(&["scaling"]);
    assert_eq!(line.lines().count(), 1);
    assert!(line.contains("5 billion pairs") && line.contains("--release"));
}

/// A full disk is an error, not a short table that looks complete.
#[cfg(target_os = "linux")]
#[test]
fn a_failed_write_is_reported() {
    let full = std::fs::File::options().write(true).open("/dev/full");
    let output = Command::new(env!("CARGO_BIN_EXE_valencia-big-o"))
        .arg("year")
        .stdout(full.unwrap())
        .output()
        .unwrap();
    assert!(!output.status.success() && !output.stderr.is_empty());
}

/// A wrong size ends with a message that names it, exit code 1 and no file.
#[test]
fn bench_refuses_a_wrong_size_and_writes_nothing() {
    let path = std::env::temp_dir().join(format!("valencia-none-{}.json", std::process::id()));
    let file = path.to_str().unwrap();
    let refused = |command: &[&str], sizes: &[&str]| {
        let output = Command::new(env!("CARGO_BIN_EXE_valencia-big-o"))
            .args(command)
            .args(sizes)
            .output()
            .unwrap();
        let message = String::from_utf8(output.stderr).unwrap();
        assert_eq!(output.status.code(), Some(1), "{sizes:?}");
        assert!(output.stdout.is_empty() && !path.exists(), "{sizes:?}");
        assert!(!message.contains("panicked"), "{message}");
        message
    };
    let huge = "99999999999999999999999";
    for size in [
        "abc", "-1", "1e5", "100_000", huge, "", " 100", "0", "9", "100001",
    ] {
        for command in [&["bench", file][..], &["scaling"]] {
            let message = refused(command, &[size]);
            assert!(message.contains(&format!("\"{size}\"")), "{message}");
            assert!(message.contains("10 to 100000"), "{message}");
        }
    }
    assert!(refused(&["bench", file], &["10", "100"]).starts_with("usage:"));
}
