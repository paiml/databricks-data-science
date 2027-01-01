//! The parts of the capture tool that need no browser.

use valencia_big_o::capture::*;

#[test]
fn base64_is_decoded_and_bad_input_is_refused() {
    assert_eq!(base64("TWFu"), Some(b"Man".to_vec()));
    assert_eq!(base64("TWE="), Some(b"Ma".to_vec()));
    assert_eq!(base64("TQ=="), Some(b"M".to_vec()));
    assert_eq!(base64("+/+/"), Some(vec![0xfb, 0xff, 0xbf]));
    assert_eq!(base64(""), Some(vec![]));
    assert_eq!(base64("TW!u"), None);
    assert_eq!(base64("TWF"), None);
}

#[test]
fn commands_end_with_a_zero_byte_and_name_their_session() {
    assert_eq!(
        command(7, None, "Target.getTargets", "{}"),
        "{\"id\":7,\"method\":\"Target.getTargets\",\"params\":{}}\0"
    );
    assert_eq!(
        command(8, Some("S1"), "Page.enable", "{}"),
        "{\"id\":8,\"sessionId\":\"S1\",\"method\":\"Page.enable\",\"params\":{}}\0"
    );
}

#[test]
fn an_answer_belongs_to_one_command() {
    assert!(answers("{\"id\":7,\"result\":{}}", 7));
    assert!(!answers("{\"id\":77,\"result\":{}}", 7));
    assert!(!answers(
        "{\"method\":\"Page.loaded\",\"params\":{\"id\":7,\"x\":1}}",
        7
    ));
}

#[test]
fn text_fields_are_read_from_an_answer() {
    let answer = "{\"id\":1,\"result\":{\"targetId\":\"AB12\",\"data\":\"\"}}";
    assert_eq!(field(answer, "targetId"), Some("AB12"));
    assert_eq!(field(answer, "data"), Some(""));
    assert_eq!(field(answer, "sessionId"), None);
}

#[test]
fn the_server_gives_only_files_of_its_folder() {
    assert_eq!(requested("GET / HTTP/1.1"), Some("index.html"));
    assert_eq!(requested("GET /a.js HTTP/1.1"), Some("a.js"));
    assert_eq!(requested("GET /?film HTTP/1.1"), Some("index.html"));
    assert_eq!(requested("GET /../secret HTTP/1.1"), None);
    assert_eq!(requested("GET //etc/passwd HTTP/1.1"), None);
    assert_eq!(requested("POST / HTTP/1.1"), None);
    assert_eq!(requested(""), None);
}

#[test]
fn files_get_their_media_type() {
    for (name, kind) in [
        ("index.html", "text/html; charset=utf-8"),
        ("a.js", "text/javascript"),
        ("a_bg.wasm", "application/wasm"),
        ("other", "application/octet-stream"),
    ] {
        assert_eq!(media_type(name), kind);
    }
}

#[test]
fn the_size_of_a_png_is_read_from_its_header() {
    let mut png = b"\x89PNG\r\n\x1a\n\0\0\0\rIHDR".to_vec();
    png.extend([0, 0, 7, 128, 0, 0, 4, 56, 8, 6]);
    assert_eq!(png_size(&png), Some((1920, 1080)));
    assert_eq!(png_size(&png[..20]), None);
    png[1] = b'J';
    assert_eq!(png_size(&png), None);
}

#[test]
fn a_picture_is_read_from_a_data_address() {
    let answer = "{\"id\":3,\"result\":{\"value\":\"data:image/png;base64,TWFu\"}}";
    assert_eq!(picture(answer), Some(b"Man".to_vec()));
    assert_eq!(picture("{\"value\":\"TWFu\"}"), None);
    assert_eq!(picture("{}"), None);
}

#[test]
fn frames_are_numbers_or_ranges() {
    let list = |text: &str| {
        let parts: Vec<String> = text.split(' ').map(str::to_string).collect();
        frame_list(&parts)
    };
    assert_eq!(list("7 3-5"), Some(vec![7, 3, 4, 5]));
    assert_eq!(list("x"), None);
    assert_eq!(list("3-x"), None);
    assert_eq!(list("10800"), None);
}
