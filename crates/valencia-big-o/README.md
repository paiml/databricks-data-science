# Why some code slows down

Five small Rust functions work on a year of daylight in Valencia, Spain, and count their own steps while the data grows from 10 to 100,000 records.

| Function | Growth | Steps at 100,000 records |
|---|---|---:|
| `lookup_sunset` | O(1) | 1 |
| `first_day_above_12h` | O(log n) | 17 |
| `peak_daily_gain` | O(n) | 100,000 |
| `rank_by_sunset` | O(n log n) | 1,724,663 |
| `closest_daylight_pair` | O(n^2) | 4,999,950,000 |

All five counts are measured. The binary search runs on a made-up sorted list, because real daylight rises for only half a year. The sort count belongs to the standard library of Rust 1.100.1.

## Run it

```bash
cd crates/valencia-big-o
cargo run --release -- scaling        # the table above, for five sizes; some seconds
cargo run --release -- scaling 1000   # does not run the two largest pair searches
cargo run --release -- year           # sunrise, sunset and daylight of 365 days
cargo run --release -- facts          # the longest day, the shortest day and more
```

Without `--release` the largest size takes more than a minute.

## What is where

- `src/solar_ephemeris.rs`: sunrise and sunset, by the method of the NOAA solar calculator. Tests compare it with a second method on every day, and with the U.S. Naval Observatory on 30 days.
- `src/complexity_bench.rs`: the five functions and their counters.
- `src/scenes.rs`, `src/webgl_scene.rs`, `web/`: the same numbers as moving pictures in a browser, with controls.
- `data/valencia-2027.json`: the numbers, the same bytes on every run. `data/benchmark-2027-01-01.json`: times of one computer on one day.
- `../../contracts/valencia-big-o-v1.yaml`: what the functions need. The build reads it, and the code refuses bad input with its sentences.

## Test it

```bash
cargo test
```

The browser tests need a headless Chrome and the built page; `tests/browser.rs` says how.

Licences and known security holes, from the root of the repo:

```bash
cargo deny --manifest-path crates/valencia-big-o/Cargo.toml check
```
