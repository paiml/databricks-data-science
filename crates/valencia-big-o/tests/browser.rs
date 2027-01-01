//! The page in a real browser: every control, every picture, no error.
//!
//! Needs a headless Chrome and the built page, so a plain `cargo test` leaves these
//! out. To build the page and run them, in the folder of this crate:
//!
//! ```bash
//! cargo install --locked wasm-bindgen-cli --version 0.2.118
//! cargo build --release --lib --target wasm32-unknown-unknown
//! wasm-bindgen --target web --no-typescript --out-dir target/page \
//!     target/wasm32-unknown-unknown/release/valencia_big_o.wasm
//! cp web/index.html target/page/
//! CHROME=google-chrome PAGE_DIR=$PWD/target/page cargo test --test browser -- --ignored
//! ```

use std::collections::HashSet;
use std::path::PathBuf;
use std::time::Duration;

use valencia_big_o::browser::Browser;
use valencia_big_o::timeline::{shots, FRAMES, STILLS};

fn open(path: &str, more: &[&str]) -> Browser {
    let page = PathBuf::from(std::env::var("PAGE_DIR").expect("PAGE_DIR: the built page"));
    Browser::open(&page, path, more).expect("the page opens")
}

fn page() -> Browser {
    let mut browser = open("", &[]);
    browser.wait_until("canvas().dataset.ready === 'yes'");
    browser
}

fn frame(browser: &mut Browser) -> u32 {
    browser.text("canvas().dataset.frame").parse().unwrap()
}

/// A picture of the page; equal pictures give equal text.
fn picture(browser: &mut Browser) -> String {
    browser.text("(redraw(), canvas().toDataURL())")
}

#[test]
#[ignore = "needs a browser and the built page"]
fn every_control_works_with_the_mouse() {
    let mut b = page();
    assert_eq!(frame(&mut b), 0);
    assert_eq!(b.text("canvas().dataset.playing"), "no");

    b.click("#play", 0.5);
    b.wait_until("Number(canvas().dataset.frame) > 20");
    assert_eq!(b.text("byId('play').textContent"), "Pause");
    b.click("#play", 0.5);
    let stopped = frame(&mut b);
    std::thread::sleep(Duration::from_millis(300));
    assert_eq!(frame(&mut b), stopped);
    assert_eq!(b.text("byId('play').textContent"), "Play");

    for (i, first) in [0, 2_700, 5_700, 9_600].into_iter().enumerate() {
        b.click(&format!("#act{}", i + 1), 0.5);
        assert_eq!(frame(&mut b), first);
    }

    for (at, low, high) in [(0.5, 5_200, 5_600), (0.9, 9_500, 10_100), (0.1, 700, 1_300)] {
        b.click("#time", at);
        let shown = frame(&mut b);
        assert!((low..=high).contains(&shown), "{at}: {shown}");
        let seconds = shown / 60;
        let expected = format!("{}:{:02}", seconds / 60, seconds % 60);
        assert_eq!(b.text("byId('clock').textContent"), expected);
    }

    assert_eq!(b.text("byId('size').disabled"), "true");
    b.click("#act3", 0.5);
    assert_eq!(b.text("byId('size').disabled"), "false");
    b.text("location.hash = '8418'");
    b.wait_until("canvas().dataset.frame === '8418'");
    let mut seen = HashSet::new();
    for (at, size, name) in [
        (0.02, "0", "10"),
        (0.25, "1", "100"),
        (0.5, "2", "1,000"),
        (0.75, "3", "10,000"),
        (0.98, "4", "100,000"),
    ] {
        b.click("#size", at);
        assert_eq!(b.text("canvas().dataset.size"), size);
        assert_eq!(b.text("byId('records').textContent"), name);
        assert!(seen.insert(picture(&mut b)), "{name} changes nothing");
    }
    assert_eq!(b.problems(), Vec::<String>::new());
}

#[test]
#[ignore = "needs a browser and the built page"]
fn every_key_works() {
    let mut b = page();
    for (key, shift, expected) in [
        ("3", false, 5_700),
        ("ArrowRight", false, 6_000),
        ("ArrowRight", true, 6_001),
        ("ArrowLeft", true, 6_000),
        ("ArrowLeft", false, 5_700),
        ("End", false, 10_799),
        ("Home", false, 0),
        ("2", false, 2_700),
        ("4", false, 9_600),
        ("1", false, 0),
    ] {
        b.key(key, shift);
        assert_eq!(frame(&mut b), expected, "{key}");
    }
    b.key(" ", false);
    b.wait_until("Number(canvas().dataset.frame) > 10");
    b.key(" ", false);
    assert_eq!(b.text("canvas().dataset.playing"), "no");
    // The space bar on a button presses the button, once.
    b.text("byId('play').focus()");
    b.key(" ", false);
    assert_eq!(b.text("canvas().dataset.playing"), "yes");
    b.key(" ", false);
    assert_eq!(b.text("canvas().dataset.playing"), "no");
    // The arrows on the time line do the same as everywhere.
    b.text("byId('time').focus()");
    b.key("Home", false);
    b.key("ArrowRight", false);
    assert_eq!(frame(&mut b), 300);
    // On the slider for the records they change the records, not the time.
    b.key("3", false);
    b.text("byId('size').focus()");
    b.key("ArrowLeft", false);
    assert_eq!(b.text("canvas().dataset.size"), "3");
    assert_eq!(frame(&mut b), 5_700);
    assert_eq!(b.problems(), Vec::<String>::new());
}

#[test]
#[ignore = "needs a browser and the built page"]
fn the_film_ends_and_starts_again() {
    let mut b = page();
    b.text("location.hash = '10760'");
    b.wait_until("canvas().dataset.frame === '10760'");
    b.click("#play", 0.5);
    b.wait_until("canvas().dataset.playing === 'no'");
    assert_eq!(frame(&mut b), FRAMES - 1);
    b.click("#play", 0.5);
    b.wait_until("Number(canvas().dataset.frame) < 300");
    assert_eq!(b.problems(), Vec::<String>::new());
}

#[test]
#[ignore = "needs a browser and the built page"]
fn every_picture_is_drawn_and_stands_still_when_it_must() {
    let mut b = open("?film", &[]);
    b.wait_until("canvas().dataset.ready === 'yes'");
    assert_eq!(b.text("getComputedStyle(byId('controls')).display"), "none");
    let mut seen = HashSet::new();
    for shot in shots() {
        // Past the first frame, which may still be the picture before.
        let png = b.frame(shot + 40).unwrap();
        assert!(png.len() > 15_000, "{shot} looks empty");
        assert!(seen.insert(png), "{shot} shows an old picture");
    }
    for (start, end) in STILLS {
        let first = b.frame(start).unwrap();
        assert!(b.frame(end - 1).unwrap() == first, "{start} moves");
    }
    assert_eq!(b.problems(), Vec::<String>::new());
}

/// The picture in 32 x 18 grey values, whatever its size.
fn small(b: &mut Browser) -> Vec<i32> {
    let values = b.text(
        "(() => { redraw(); const s = new OffscreenCanvas(32, 18).getContext('2d'); \
         s.imageSmoothingQuality = 'high'; s.drawImage(canvas(), 0, 0, 32, 18); \
         return [...s.getImageData(0, 0, 32, 18).data].filter((_, i) => i % 4 === 1).join(); })()",
    );
    values.split(',').map(|v| v.parse().unwrap()).collect()
}

#[test]
#[ignore = "needs a browser and the built page"]
fn the_page_fits_large_and_small_windows() {
    let mut b = page();
    b.text("location.hash = '600'");
    b.wait_until("canvas().dataset.frame === '600'");
    let full = small(&mut b);
    for (width, height, ratio) in [
        (1_920, 1_080, 1),
        (1_280, 720, 1),
        (390, 844, 3),
        (360, 640, 2),
    ] {
        b.window(width, height, ratio);
        b.wait_until(&format!("innerWidth === {width} && canvas().width === Math.min(3840, Math.round(canvas().clientWidth * {ratio}))"));
        let fits = b.text("document.documentElement.scrollWidth <= innerWidth");
        assert_eq!(fits, "true", "{width}");
        let shape: f64 = b
            .text("canvas().clientWidth / canvas().clientHeight")
            .parse()
            .unwrap();
        assert!((shape - 16.0 / 9.0).abs() < 0.02, "{width}: {shape}");
        let now = small(&mut b);
        let differ = full.iter().zip(&now).filter(|(a, b)| (*a - *b).abs() > 40);
        assert!(differ.count() <= 12, "{width} shows another picture");
        for id in ["play", "time", "act1", "act4", "size"] {
            let inside = b.text(&format!("(r => r.left >= 0 && r.right <= innerWidth && r.bottom <= innerHeight)(byId('{id}').getBoundingClientRect())"));
            assert_eq!(inside, "true", "{id} at {width}");
        }
        b.click("#act2", 0.5);
        assert_eq!(frame(&mut b), 2_700);
        b.click("#act1", 0.5);
    }
    assert_eq!(b.problems(), Vec::<String>::new());
}

#[test]
#[ignore = "needs a browser and the built page"]
fn every_control_has_a_name_and_the_picture_has_words() {
    let mut b = page();
    let unnamed = "[...document.querySelectorAll('button, input')].filter(e => !(e.textContent || e.ariaLabel || e.labels?.length)).length";
    assert_eq!(b.text(unnamed), "0");
    b.click("#act2", 0.5);
    assert!(b
        .text("canvas().ariaLabel")
        .contains("These curves only LOOK like"));
}

#[test]
#[ignore = "needs a browser and the built page"]
fn without_webgl_the_page_says_so_and_shows_the_table() {
    let mut b = open("", &["--disable-3d-apis"]);
    b.wait_until("!byId('problem').hidden");
    let text = b.text("byId('problem').textContent");
    assert!(
        text.contains("WebGL2") && text.contains("4,999,950,000"),
        "{text}"
    );
    assert_eq!(b.text("getComputedStyle(byId('controls')).display"), "none");
}

/// The browser ends by its own command and returns its own exit code.
#[test]
#[ignore = "needs a browser and the built page"]
fn the_browser_closes_itself_when_asked() {
    let status = page().close().expect("the browser closes");
    assert!(status.success(), "{status}");
}
