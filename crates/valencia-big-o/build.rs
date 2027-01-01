//! Reads the preconditions of the contract and hands each one to the code as `PRE_<NAME>`.
//!
//! The code uses them with `env!`, so it does not compile when the contract loses one.
//! Cuts the code that the film shows out of the source.
//! Also records the compiler, for the benchmark file.
use std::process::Command;

const CONTRACT: &str = "../../contracts/valencia-big-o-v1.yaml";
const SOURCE: &str = "src/complexity_bench.rs";

/// Name and text of every `- "NAME: text"` item under a `preconditions:` key.
pub fn preconditions(yaml: &str) -> Vec<(String, String)> {
    let mut inside = false;
    let mut found = Vec::new();
    for line in yaml.lines().map(str::trim) {
        if let Some(item) = line.strip_prefix("- ").filter(|_| inside) {
            let (name, text) = item
                .trim_matches('"')
                .split_once(": ")
                .expect("a precondition is written \"NAME: text\"");
            found.push((name.to_string(), text.to_string()));
        } else {
            inside = line == "preconditions:";
        }
    }
    found
}

/// The code that the film shows: where each piece begins and ends in the source.
const SHOWN: [(&str, &str); 3] = [
    ("days.get(", ")"),
    ("for (i, day) in", "{"),
    ("for i in 0..", ")..days.len() {"),
];

/// The text from `from` to the next `to`, without the indent of its first line.
pub fn cut(source: &str, from: &str, to: &str) -> String {
    assert_eq!(source.matches(from).count(), 1, "{from} must be there once");
    let start = source.find(from).unwrap_or_default();
    let length = source[start..].find(to).expect("the piece has an end") + to.len();
    let line = source[..start].rfind('\n').map_or(0, |end| end + 1);
    let indent = source[line..].len() - source[line..].trim_start().len();
    let piece = &source[start..start + length];
    piece.replace(&format!("\n{}", " ".repeat(indent)), "\n")
}

fn main() {
    println!("cargo:rerun-if-changed=build.rs");
    println!("cargo:rerun-if-changed={CONTRACT}");
    let yaml = std::fs::read_to_string(CONTRACT).expect("the contract is in the repo");
    for (name, text) in preconditions(&yaml) {
        println!("cargo:rustc-env=PRE_{name}={text}");
    }

    println!("cargo:rerun-if-changed={SOURCE}");
    let source = std::fs::read_to_string(SOURCE).expect("the source is there");
    let shown = SHOWN.map(|(from, to)| cut(&source, from, to));
    let folder = std::env::var("OUT_DIR").expect("cargo names a folder");
    std::fs::write(format!("{folder}/excerpts.rs"), format!("{shown:?}"))
        .expect("the folder can be written");

    let rustc = std::env::var("RUSTC").unwrap_or_else(|_| "rustc".into());
    let version = Command::new(rustc)
        .arg("--version")
        .output()
        .ok()
        .and_then(|out| String::from_utf8(out.stdout).ok())
        .unwrap_or_else(|| "unknown".into());
    println!("cargo:rustc-env=BUILD_RUSTC={}", version.trim());
    let target = std::env::var("TARGET").unwrap_or_else(|_| "unknown".into());
    println!("cargo:rustc-env=BUILD_TARGET={target}");
}
