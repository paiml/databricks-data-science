//! Parts of the capture tool that need no browser: the DevTools pipe protocol,
//! the answers of a small local web server, and a look at a PNG header.

use crate::timeline::FRAMES;

/// The value of one base64 digit.
fn digit(byte: u8) -> Option<u8> {
    const DIGITS: &[u8] = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    DIGITS.iter().position(|&d| d == byte).map(|at| at as u8)
}

/// Decodes padded base64; `None` for anything else.
pub fn base64(text: &str) -> Option<Vec<u8>> {
    if !text.len().is_multiple_of(4) {
        return None;
    }
    let digits = text.trim_end_matches('=');
    let mut out = Vec::with_capacity(digits.len() * 3 / 4);
    let (mut bits, mut held) = (0_u32, 0);
    for byte in digits.bytes() {
        let value = digit(byte)?;
        bits = bits << 6 | u32::from(value);
        held += 6;
        if held >= 8 {
            held -= 8;
            out.push((bits >> held) as u8);
        }
    }
    Some(out)
}

/// One DevTools command as Chrome reads it from its pipe.
pub fn command(id: u32, session: Option<&str>, method: &str, params: &str) -> String {
    let session = session.map_or(String::new(), |s| format!("\"sessionId\":\"{s}\","));
    format!("{{\"id\":{id},{session}\"method\":\"{method}\",\"params\":{params}}}\0")
}

/// Whether `message` is the answer to command `id`, and not an event.
pub fn answers(message: &str, id: u32) -> bool {
    message.starts_with(&format!("{{\"id\":{id},"))
}

/// The value of a text field. Good for values without quotes: ids and base64.
pub fn field<'a>(message: &'a str, name: &str) -> Option<&'a str> {
    let (_, rest) = message.split_once(&format!("\"{name}\":\""))?;
    rest.split_once('"').map(|(value, _)| value)
}

/// The file that a request line asks for; `None` when it is not one of ours.
pub fn requested(line: &str) -> Option<&str> {
    let path = line.strip_prefix("GET /")?.split([' ', '?']).next()?;
    match path {
        "" => Some("index.html"),
        _ if path.starts_with('/') || path.contains("..") => None,
        _ => Some(path),
    }
}

/// The media type of a file name.
pub fn media_type(name: &str) -> &'static str {
    match name.rsplit_once('.').map_or("", |(_, end)| end) {
        "html" => "text/html; charset=utf-8",
        "js" => "text/javascript",
        "wasm" => "application/wasm",
        _ => "application/octet-stream",
    }
}

/// Width and height of a PNG.
pub fn png_size(bytes: &[u8]) -> Option<(u32, u32)> {
    let sizes = bytes.strip_prefix(b"\x89PNG\r\n\x1a\n\0\0\0\rIHDR")?;
    let number = |at: usize| {
        let four = sizes.get(at..at + 4)?;
        Some(u32::from_be_bytes(four.try_into().ok()?))
    };
    Some((number(0)?, number(4)?))
}

/// The PNG in the answer to a script that returns it as a `data:` address.
pub fn picture(answer: &str) -> Option<Vec<u8>> {
    base64(field(answer, "value")?.strip_prefix("data:image/png;base64,")?)
}

/// Frame numbers from texts like `1200` and `0-10799`; `None` outside the film.
pub fn frame_list(parts: &[String]) -> Option<Vec<u32>> {
    let mut frames = Vec::new();
    for part in parts {
        let (first, last) = part.split_once('-').unwrap_or((part, part));
        let first: u32 = first.parse().ok()?;
        let last: u32 = last.parse().ok()?;
        frames.extend(first..=last);
    }
    frames.iter().all(|&f| f < FRAMES).then_some(frames)
}
