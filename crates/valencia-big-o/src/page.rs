//! The page: picture, controls and keys. Runs only in a browser, so it decides
//! little: what a control does is in `controls`, what is shown in `scenes`.

use std::cell::RefCell;

use wasm_bindgen::prelude::*;
use web_sys::{
    js_sys, Event, EventTarget, FontFace, HtmlButtonElement, HtmlCanvasElement, HtmlElement,
    HtmlInputElement, KeyboardEvent, WebGl2RenderingContext as Gl,
};

use crate::complexity_bench::SIZES;
use crate::controls::{
    clock, counts_table, frame_after, key_action, picture_size, size_works, Action,
};
use crate::layout::grouped;
use crate::scenes::Film;
use crate::timeline::{ACTS, FRAMES};
use crate::webgl_scene::Renderer;

const FONTS: [(&str, &[u8]); 2] = [
    ("Inter", include_bytes!("../web/fonts/Inter-Bold.ttf")),
    (
        "Code",
        include_bytes!("../web/fonts/JetBrainsMono-Bold.ttf"),
    ),
];

type Result<T> = std::result::Result<T, JsValue>;

struct Page {
    film: Film,
    renderer: Renderer,
    canvas: HtmlCanvasElement,
    size: usize,
    frame: u32,
    /// When playing: the time of the start, and the frame shown then.
    playing: Option<(f64, u32)>,
}

thread_local! {
    static PAGE: RefCell<Option<Page>> = const { RefCell::new(None) };
}

fn window() -> web_sys::Window {
    web_sys::window().expect("the page has a window")
}

fn document() -> web_sys::Document {
    window().document().expect("the page has a document")
}

fn element<T: JsCast>(id: &str) -> Result<T> {
    let found = document().get_element_by_id(id).ok_or(id)?;
    Ok(found.dyn_into()?)
}

fn now() -> f64 {
    window().performance().map_or(0.0, |clock| clock.now())
}

/// What the page shows or has to say goes into `data-` attributes of the canvas.
fn tell(canvas: &HtmlCanvasElement, name: &str, value: &str) {
    // A canvas always takes an attribute.
    let _ = canvas.dataset().set(name, value);
}

/// Does something with the page; a fault is told on the canvas and in the console.
fn with_page(act: impl FnOnce(&mut Page) -> Result<()>) {
    PAGE.with_borrow_mut(|page| {
        if let Some(page) = page {
            if let Err(error) = act(page) {
                tell(&page.canvas, "error", &format!("{error:?}"));
                web_sys::console::error_1(&error);
            }
        }
    });
}

impl Page {
    /// Draws a frame and sets the controls to it.
    fn show(&mut self, frame: u32) -> Result<()> {
        self.frame = frame.min(FRAMES - 1);
        let scene = self.film.scene(self.frame);
        self.renderer.draw(&scene)?;
        let words: Vec<&str> = scene.labels.iter().map(|l| l.text.as_str()).collect();
        self.canvas.set_attribute("aria-label", &words.join(". "))?;
        tell(&self.canvas, "frame", &self.frame.to_string());
        tell(&self.canvas, "size", &self.size.to_string());
        let playing = self.playing.is_some();
        tell(&self.canvas, "playing", if playing { "yes" } else { "no" });
        element::<HtmlInputElement>("time")?.set_value(&self.frame.to_string());
        element::<HtmlElement>("clock")?.set_text_content(Some(&clock(self.frame)));
        let name = if playing { "Pause" } else { "Play" };
        element::<HtmlElement>("play")?.set_text_content(Some(name));
        element::<HtmlInputElement>("size")?.set_disabled(!size_works(self.frame));
        let records = grouped(SIZES[self.size] as u64);
        element::<HtmlElement>("records")?.set_text_content(Some(&records));
        Ok(())
    }

    /// Shows a frame that the user has chosen. The film goes on from there if it plays.
    fn go(&mut self, frame: u32) -> Result<()> {
        self.playing = self.playing.map(|_| (now(), frame));
        self.show(frame)
    }

    fn play_or_pause(&mut self) -> Result<()> {
        self.playing = match self.playing {
            Some(_) => None,
            None if self.frame == FRAMES - 1 => Some((now(), 0)),
            None => Some((now(), self.frame)),
        };
        if self.playing.is_some() {
            next_tick()?;
        }
        self.show(self.playing.map_or(self.frame, |(_, frame)| frame))
    }

    fn tick(&mut self) -> Result<()> {
        let Some((since, from)) = self.playing else {
            return Ok(());
        };
        let frame = frame_after(from, now() - since);
        if frame == FRAMES - 1 {
            self.playing = None;
        } else {
            next_tick()?;
        }
        self.show(frame)
    }

    /// Gives the picture the real pixels of its place.
    fn fit(&mut self) -> Result<()> {
        let width = f64::from(self.canvas.client_width());
        let size = picture_size(width, window().device_pixel_ratio());
        if size != (self.canvas.width(), self.canvas.height()) {
            self.canvas.set_width(size.0);
            self.canvas.set_height(size.1);
            self.renderer.resize(size)?;
        }
        self.show(self.frame)
    }
}

fn next_tick() -> Result<()> {
    let tick = Closure::once_into_js(|| with_page(Page::tick));
    window().request_animation_frame(tick.unchecked_ref())?;
    Ok(())
}

/// The frame in the address, `#1200`.
fn address() -> u32 {
    let hash = window().location().hash().unwrap_or_default();
    hash.trim_start_matches('#').parse().unwrap_or(0)
}

/// Draws one frame and reads it back as a PNG in the same call, before the
/// browser may clear the picture. The result depends on the frame number only.
#[wasm_bindgen]
pub fn frame_png(frame: u32) -> Result<String> {
    PAGE.with_borrow_mut(|page| {
        let page = page.as_mut().ok_or("the page is not ready")?;
        page.renderer.draw(&page.film.scene(frame))?;
        page.canvas.to_data_url()
    })
}

fn listen(target: &EventTarget, name: &str, act: impl FnMut(Event) + 'static) -> Result<()> {
    let act = Closure::<dyn FnMut(Event)>::new(act);
    target.add_event_listener_with_callback(name, act.as_ref().unchecked_ref())?;
    // The listener lives as long as the page.
    act.forget();
    Ok(())
}

fn press(event: &Event) -> Option<()> {
    let key: &KeyboardEvent = event.dyn_ref()?;
    let target = event.target()?;
    // The browser already handles keys for a button and for the other slider.
    let button = target.dyn_ref::<HtmlButtonElement>().is_some() && key.key() == " ";
    let size = target
        .dyn_ref::<HtmlElement>()
        .is_some_and(|e| e.id() == "size");
    if button || size || key.ctrl_key() || key.alt_key() || key.meta_key() {
        return None;
    }
    with_page(|page| {
        match key_action(&key.key(), key.shift_key(), page.frame) {
            Some(Action::PlayOrPause) => page.play_or_pause()?,
            Some(Action::Show(frame)) => page.go(frame)?,
            None => return Ok(()),
        }
        key.prevent_default();
        Ok(())
    });
    Some(())
}

fn connect() -> Result<()> {
    let number = |event: &Event| -> Option<u32> {
        let input: HtmlInputElement = event.target()?.dyn_into().ok()?;
        input.value().parse().ok()
    };
    listen(&element::<EventTarget>("play")?, "click", |_| {
        with_page(Page::play_or_pause)
    })?;
    listen(&element::<EventTarget>("time")?, "input", move |event| {
        with_page(|page| page.go(number(&event).unwrap_or(0)));
    })?;
    listen(&element::<EventTarget>("size")?, "input", move |event| {
        with_page(|page| {
            page.size = number(&event)
                .map_or(0, |n| n as usize)
                .min(SIZES.len() - 1);
            page.film = Film::new(page.size);
            page.show(page.frame)
        });
    })?;
    for (i, first) in ACTS.into_iter().enumerate() {
        let button = element::<EventTarget>(&format!("act{}", i + 1))?;
        listen(&button, "click", move |_| with_page(|page| page.go(first)))?;
    }
    listen(&window(), "keydown", |event| {
        press(&event);
    })?;
    listen(&window(), "resize", |_| with_page(Page::fit))?;
    listen(&window(), "hashchange", |_| {
        with_page(|page| page.go(address()));
    })
}

fn open(canvas: &HtmlCanvasElement) -> Result<Page> {
    let options = js_sys::Object::new();
    for (name, value) in [
        ("alpha", JsValue::FALSE),
        ("antialias", JsValue::FALSE),
        ("depth", JsValue::FALSE),
        ("powerPreference", JsValue::from_str("high-performance")),
    ] {
        js_sys::Reflect::set(&options, &JsValue::from_str(name), &value)?;
    }
    let gl: Gl = canvas
        .get_context_with_context_options("webgl2", &options)?
        .ok_or("This browser cannot draw the film: it has no WebGL2.")?
        .dyn_into()?;
    if gl.get_extension("WEBGL_debug_renderer_info")?.is_some() {
        let name = gl.get_parameter(web_sys::WebglDebugRendererInfo::UNMASKED_RENDERER_WEBGL)?;
        tell(canvas, "renderer", &name.as_string().unwrap_or_default());
    }
    let size = SIZES.len() - 1;
    Ok(Page {
        film: Film::new(size),
        renderer: Renderer::new(gl, (canvas.width(), canvas.height()))?,
        canvas: canvas.clone(),
        size,
        frame: 0,
        playing: None,
    })
}

fn begin(canvas: &HtmlCanvasElement) -> Result<()> {
    let film = window().location().search()?.starts_with("?film");
    PAGE.set(Some(open(canvas)?));
    let controls = element::<HtmlElement>("controls")?;
    controls.set_hidden(film);
    if film {
        document().body().ok_or("no body")?.set_class_name("film");
        with_page(|page| page.show(address()));
    } else {
        connect()?;
        with_page(|page| {
            page.frame = address();
            page.fit()
        });
    }
    tell(canvas, "ready", "yes");
    Ok(())
}

/// Without a picture the page still says what it would have shown.
fn give_up(canvas: &HtmlCanvasElement, error: &JsValue) -> Result<()> {
    let text = error.as_string().unwrap_or(format!("{error:?}"));
    tell(canvas, "error", &text);
    canvas.set_hidden(true);
    element::<HtmlElement>("controls")?.set_hidden(true);
    let problem = element::<HtmlElement>("problem")?;
    let table = counts_table();
    problem.set_text_content(Some(&format!(
        "{text}\n\nSteps of the five algorithms, measured:\n\n{table}"
    )));
    problem.set_hidden(false);
    Ok(())
}

#[wasm_bindgen(start)]
pub fn start() -> Result<()> {
    let canvas: HtmlCanvasElement = document()
        .query_selector("canvas")?
        .ok_or("no canvas")?
        .dyn_into()?;
    let loading = js_sys::Array::new();
    for (name, bytes) in FONTS {
        let font = FontFace::new_with_u8_array(name, bytes)?;
        document().fonts().add(&font)?;
        loading.push(font.load()?.as_ref());
    }
    let ready = Closure::once(move |_: JsValue| {
        if let Err(error) = begin(&canvas) {
            // Nothing is left to do if even the text cannot be shown.
            let _ = give_up(&canvas, &error);
        }
    });
    let _ = js_sys::Promise::all(&loading).then(&ready);
    ready.forget();
    Ok(())
}
