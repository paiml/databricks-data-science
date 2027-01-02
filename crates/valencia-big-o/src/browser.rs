//! A headless Chrome over its pipe, and a small web server for the page.
//! Used by the capture program and by the browser test. It needs no display.

use std::error::Error;
use std::io::{BufRead, BufReader, Read, Write};
use std::net::{TcpListener, TcpStream};
use std::path::{Path, PathBuf};
use std::process::{Child, ChildStdin, ChildStdout, Command, ExitStatus, Stdio};
use std::sync::atomic::{AtomicU32, Ordering};
use std::time::{Duration, Instant};

use crate::capture::{answers, command, field, media_type, picture, png_size, requested};

/// Size of a frame of the film.
pub const SIZE: (u32, u32) = (1920, 1080);
const PATIENCE: Duration = Duration::from_secs(60);
/// A notice about speed when a headless browser reads its picture back. Not a
/// fault of the page; every other warning counts.
const READING_BACK: &str = "GPU stall due to ReadPixels";
/// Short names for the scripts below.
const NAMES: &str = "const canvas = () => document.querySelector('canvas'); \
                     const byId = id => document.getElementById(id); \
                     const redraw = () => dispatchEvent(new Event('hashchange'));";

pub type Result<T> = std::result::Result<T, Box<dyn Error>>;

pub struct Browser {
    process: Child,
    profile: PathBuf,
    commands: ChildStdin,
    messages: BufReader<ChildStdout>,
    session: Option<String>,
    last: u32,
    problems: Vec<String>,
}

impl Browser {
    /// Starts the browser and opens the page in `folder`. `CHROME` names the
    /// browser, `CHROME_ARGS` adds arguments.
    pub fn open(folder: &Path, path: &str, more: &[&str]) -> Result<Self> {
        static COUNT: AtomicU32 = AtomicU32::new(0);
        let listener = TcpListener::bind("127.0.0.1:0")?;
        let port = listener.local_addr()?.port();
        let folder = folder.to_path_buf();
        std::thread::spawn(move || serve(&listener, &folder));
        let number = COUNT.fetch_add(1, Ordering::Relaxed);
        let name = format!("valencia-browser-{}-{number}", std::process::id());
        let mut browser = Self::start(std::env::temp_dir().join(name), more)?;

        let target = browser.ask("Target.createTarget", "{\"url\":\"about:blank\"}")?;
        let target = field(&target, "targetId").ok_or("no page")?;
        let attach = format!("{{\"targetId\":\"{target}\",\"flatten\":true}}");
        let session = browser.ask("Target.attachToTarget", &attach)?;
        browser.session = field(&session, "sessionId").map(str::to_string);
        for domain in ["Runtime.enable", "Log.enable", "Page.enable"] {
            browser.ask(domain, "{}")?;
        }
        let names = format!("{{\"source\":\"{}\"}}", NAMES.replace("const ", "var "));
        browser.ask("Page.addScriptToEvaluateOnNewDocument", &names)?;
        let url = format!("{{\"url\":\"http://127.0.0.1:{port}/{path}\"}}");
        browser.ask("Page.navigate", &url)?;
        browser.wait_until("location.protocol === 'http:' && document.readyState === 'complete'");
        Ok(browser)
    }

    /// Chrome reads commands from file 3 and writes answers to file 4. The
    /// shell joins these to the input and output of the process.
    fn start(profile: PathBuf, more: &[&str]) -> Result<Self> {
        let chrome = std::env::var("CHROME").unwrap_or("chrome-headless-shell".into());
        let extra = std::env::var("CHROME_ARGS").unwrap_or_default();
        let mut process = Command::new("sh")
            .args(["-c", "exec \"$0\" \"$@\" 3<&0 4>&1 </dev/null >/dev/null"])
            .arg(chrome)
            .args(["--headless", "--remote-debugging-pipe", "--hide-scrollbars"])
            .args(["--no-first-run", "--force-device-scale-factor=1"])
            .arg(format!("--window-size={},{}", SIZE.0, SIZE.1))
            .arg("--force-color-profile=srgb")
            // The page is our own, so drawing without a graphics card is allowed.
            .arg("--enable-unsafe-swiftshader")
            .arg(format!("--user-data-dir={}", profile.display()))
            .args(extra.split_whitespace())
            .args(more)
            .env_remove("DISPLAY")
            .env_remove("WAYLAND_DISPLAY")
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::null())
            .spawn()?;
        let commands = process.stdin.take().ok_or("no input")?;
        let messages = BufReader::new(process.stdout.take().ok_or("no output")?);
        Ok(Self {
            process,
            profile,
            commands,
            messages,
            session: None,
            last: 0,
            problems: Vec::new(),
        })
    }

    fn ask(&mut self, method: &str, params: &str) -> Result<String> {
        self.last += 1;
        let text = command(self.last, self.session.as_deref(), method, params);
        self.commands.write_all(text.as_bytes())?;
        self.commands.flush()?;
        loop {
            let mut message = Vec::new();
            if self.messages.read_until(0, &mut message)? == 0 {
                return Err("the browser has closed".into());
            }
            message.pop();
            let message = String::from_utf8(message)?;
            if answers(&message, self.last) {
                return match message.contains("\"error\":{") {
                    true => Err(message.into()),
                    false => Ok(message),
                };
            }
            let thrown = message.contains("\"method\":\"Runtime.exceptionThrown\"");
            let logged = ["Runtime.consoleAPICalled", "Log.entryAdded"]
                .iter()
                .any(|name| message.contains(&format!("\"method\":\"{name}\"")));
            let bad = ["\"error\"", "\"warning\""]
                .iter()
                .any(|kind| message.contains(kind));
            if thrown || (logged && bad && !message.contains(READING_BACK)) {
                self.problems.push(message);
            }
        }
    }

    /// Errors and warnings of the page so far.
    pub fn problems(&mut self) -> Vec<String> {
        // One more question, so that everything said before it has been read.
        let _ = self.text("0");
        std::mem::take(&mut self.problems)
    }

    fn evaluate(&mut self, script: &str) -> Result<String> {
        let script = script.replace('\\', "\\\\").replace('"', "\\\"");
        let params =
            format!("{{\"expression\":\"{script}\",\"awaitPromise\":true,\"returnByValue\":true}}");
        let answer = self.ask("Runtime.evaluate", &params)?;
        match answer.contains("\"exceptionDetails\"") {
            true => Err(answer.chars().take(900).collect::<String>().into()),
            false => Ok(answer),
        }
    }

    /// The value of a script as text. Panics with the fault: for tests.
    pub fn text(&mut self, script: &str) -> String {
        let answer = self.evaluate(&format!("String({script})"));
        let answer = answer.unwrap_or_else(|error| panic!("{script}: {error}"));
        field(&answer, "value").unwrap_or_default().to_string()
    }

    /// Waits until a script is true. Panics when that takes too long: for tests.
    pub fn wait_until(&mut self, script: &str) {
        let begin = Instant::now();
        while self.text(script) != "true" {
            assert!(begin.elapsed() < PATIENCE, "waited too long for {script}");
            std::thread::sleep(Duration::from_millis(10));
        }
    }

    /// A real mouse click on an element, at a part of its width.
    pub fn click(&mut self, element: &str, at: f64) {
        let place = self.text(&format!(
            "(r => [r.left + r.width * {at}, r.top + r.height / 2])\
             (document.querySelector('{element}').getBoundingClientRect())"
        ));
        let (x, y) = place.split_once(',').expect("two numbers");
        for kind in ["mousePressed", "mouseReleased"] {
            let params = format!(
                "{{\"type\":\"{kind}\",\"x\":{x},\"y\":{y},\"button\":\"left\",\"clickCount\":1}}"
            );
            self.ask("Input.dispatchMouseEvent", &params)
                .expect("a click");
        }
    }

    /// A real key press.
    pub fn key(&mut self, key: &str, shift: bool) {
        let code = key_code(key);
        let modifiers = if shift { 8 } else { 0 };
        let text = if key.len() == 1 {
            format!(",\"text\":\"{key}\"")
        } else {
            String::new()
        };
        for (kind, text) in [("keyDown", text.as_str()), ("keyUp", "")] {
            let params = format!(
                "{{\"type\":\"{kind}\",\"key\":\"{key}\",\"windowsVirtualKeyCode\":{code},\
                 \"modifiers\":{modifiers}{text}}}"
            );
            self.ask("Input.dispatchKeyEvent", &params).expect("a key");
        }
    }

    /// Gives the window another size, with `ratio` pixels for each point.
    pub fn window(&mut self, width: u32, height: u32, ratio: u32) {
        let params = format!(
            "{{\"width\":{width},\"height\":{height},\"deviceScaleFactor\":{ratio},\"mobile\":false}}"
        );
        self.ask("Emulation.setDeviceMetricsOverride", &params)
            .expect("another window size");
    }

    /// Waits for the page; a fault that it reports is an error here.
    pub fn wait_for_page(&mut self) -> Result<()> {
        let begin = Instant::now();
        while begin.elapsed() < PATIENCE {
            let error = self.text("canvas()?.dataset.error ?? ''");
            if !error.is_empty() {
                return Err(error.into());
            }
            if self.text("canvas()?.dataset.ready ?? ''") == "yes" {
                return Ok(());
            }
            std::thread::sleep(Duration::from_millis(20));
        }
        Err("the page did not become ready".into())
    }

    /// Asks the browser to close and waits until it has. It is never ended by force:
    /// one that stays open is an error that names it.
    pub fn close(&mut self) -> Result<ExitStatus> {
        if let Some(status) = self.process.try_wait()? {
            return Ok(status);
        }
        self.session = None;
        // The browser may close before it answers; what counts is its end.
        let _ = self.ask("Browser.close", "{}");
        let begin = Instant::now();
        while begin.elapsed() < PATIENCE {
            if let Some(status) = self.process.try_wait()? {
                return Ok(status);
            }
            std::thread::sleep(Duration::from_millis(20));
        }
        Err("it was asked to close and is still open".into())
    }

    /// One call draws the frame and returns its PNG.
    pub fn frame(&mut self, frame: u32) -> Result<Vec<u8>> {
        let script = format!("import('/valencia_big_o.js').then(m => m.frame_png({frame}))");
        let answer = self.evaluate(&script)?;
        let png = picture(&answer).ok_or("the page gave no picture")?;
        match png_size(&png) {
            Some(SIZE) => Ok(png),
            other => Err(format!("the picture has the size {other:?}").into()),
        }
    }
}

impl Drop for Browser {
    fn drop(&mut self) {
        match self.close() {
            // The profile may still be in use by a browser that did not close.
            Ok(_) => drop(std::fs::remove_dir_all(&self.profile)),
            Err(error) => eprintln!("browser {}: {error}", self.process.id()),
        }
    }
}

/// The number that a browser gives to a key.
fn key_code(key: &str) -> u32 {
    let named = [
        ("End", 35),
        ("Home", 36),
        ("ArrowLeft", 37),
        ("ArrowRight", 39),
    ];
    let found = named.iter().find(|(name, _)| *name == key);
    found.map_or(u32::from(key.as_bytes()[0]), |(_, code)| *code)
}

fn serve(listener: &TcpListener, folder: &Path) {
    for stream in listener.incoming().flatten() {
        // A broken connection concerns only that request.
        let _ = answer(stream, folder);
    }
}

fn answer(mut stream: TcpStream, folder: &Path) -> Result<()> {
    let mut head = BufReader::new(stream.try_clone()?.take(16_384));
    let mut first = String::new();
    head.read_line(&mut first)?;
    let mut line = String::new();
    while head.read_line(&mut line)? > 2 {
        line.clear();
    }
    let found = requested(first.trim_end())
        .and_then(|name| Some((name, std::fs::read(folder.join(name)).ok()?)));
    let (status, kind, body) = match found {
        Some((name, body)) => ("200 OK", media_type(name), body),
        None => ("404 Not Found", "text/plain", Vec::new()),
    };
    write!(
        stream,
        "HTTP/1.1 {status}\r\nContent-Type: {kind}\r\nContent-Length: {}\r\nConnection: close\r\n\r\n",
        body.len()
    )?;
    stream.write_all(&body)?;
    Ok(())
}
