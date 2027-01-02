//! Draws a [`Scene`] with WebGL2. Runs only in a browser, so it decides nothing:
//! sizes, places, colours and time come from `layout` and `timeline`.

use std::collections::HashMap;

use glam::{Mat4, Vec3};
use wasm_bindgen::{JsCast, JsValue};
use web_sys::{
    js_sys, CanvasRenderingContext2d, HtmlCanvasElement, WebGl2RenderingContext as Gl, WebGlBuffer,
    WebGlFramebuffer, WebGlProgram, WebGlRenderbuffer, WebGlTexture, WebGlVertexArrayObject,
};

use crate::layout::{Label, Scene, HEIGHT, WIDTH};

/// Samples for each pixel. Fewer would change the film, so fewer is an error.
const SAMPLES: i32 = 4;
const SHADOW_SIZE: i32 = 4096;
/// Text is drawn at twice its size and read with smoothing.
const TEXT_SCALE: f32 = 2.0;
/// Space around a text in its picture, in ems.
const TEXT_ROOM: f32 = 0.25;
const FLOATS: usize = 11;
const LIGHT_AIM: Vec3 = Vec3::new(0.0, 8.0, 0.0);

type Result<T> = std::result::Result<T, JsValue>;

struct Target {
    framebuffer: WebGlFramebuffer,
    buffers: Vec<WebGlRenderbuffer>,
    size: (i32, i32),
}

impl Target {
    fn free(&self, gl: &Gl) {
        gl.delete_framebuffer(Some(&self.framebuffer));
        for buffer in &self.buffers {
            gl.delete_renderbuffer(Some(buffer));
        }
    }
}

struct Text {
    texture: WebGlTexture,
    size: (f32, f32),
}

pub struct Renderer {
    gl: Gl,
    solid: WebGlProgram,
    depth: WebGlProgram,
    ground: WebGlProgram,
    text: WebGlProgram,
    boxes: WebGlVertexArrayObject,
    empty: WebGlVertexArrayObject,
    instances: WebGlBuffer,
    shadow_map: WebGlTexture,
    shadow: WebGlFramebuffer,
    smooth: Target,
    resolved: Target,
    texts: HashMap<(String, u32, [u8; 3], bool), Text>,
}

fn need<T>(value: Option<T>, what: &str) -> Result<T> {
    value.ok_or_else(|| JsValue::from_str(what))
}

fn program(gl: &Gl, vertex: &str, fragment: &str) -> Result<WebGlProgram> {
    let program = need(gl.create_program(), "no program")?;
    for (kind, source) in [(Gl::VERTEX_SHADER, vertex), (Gl::FRAGMENT_SHADER, fragment)] {
        let shader = need(gl.create_shader(kind), "no shader")?;
        gl.shader_source(&shader, source);
        gl.compile_shader(&shader);
        if !gl
            .get_shader_parameter(&shader, Gl::COMPILE_STATUS)
            .is_truthy()
        {
            let log = gl.get_shader_info_log(&shader).unwrap_or_default();
            return Err(JsValue::from_str(&log));
        }
        gl.attach_shader(&program, &shader);
    }
    gl.link_program(&program);
    if gl
        .get_program_parameter(&program, Gl::LINK_STATUS)
        .is_truthy()
    {
        Ok(program)
    } else {
        let log = gl.get_program_info_log(&program).unwrap_or_default();
        Err(JsValue::from_str(&log))
    }
}

fn complete(gl: &Gl, what: &str) -> Result<()> {
    if gl.check_framebuffer_status(Gl::FRAMEBUFFER) == Gl::FRAMEBUFFER_COMPLETE {
        Ok(())
    } else {
        Err(JsValue::from_str(what))
    }
}

/// A picture with four samples a pixel, colour and depth.
fn smooth_target(gl: &Gl, size: (i32, i32)) -> Result<Target> {
    let most = gl
        .get_parameter(Gl::MAX_SAMPLES)?
        .as_f64()
        .unwrap_or_default();
    if most < f64::from(SAMPLES) {
        return Err(JsValue::from_str("fewer than 4 samples per pixel"));
    }
    let framebuffer = need(gl.create_framebuffer(), "no framebuffer")?;
    let mut buffers = Vec::new();
    gl.bind_framebuffer(Gl::FRAMEBUFFER, Some(&framebuffer));
    for (format, place) in [
        (Gl::RGBA8, Gl::COLOR_ATTACHMENT0),
        (Gl::DEPTH_COMPONENT24, Gl::DEPTH_ATTACHMENT),
    ] {
        let buffer = need(gl.create_renderbuffer(), "no renderbuffer")?;
        gl.bind_renderbuffer(Gl::RENDERBUFFER, Some(&buffer));
        gl.renderbuffer_storage_multisample(Gl::RENDERBUFFER, SAMPLES, format, size.0, size.1);
        gl.framebuffer_renderbuffer(Gl::FRAMEBUFFER, place, Gl::RENDERBUFFER, Some(&buffer));
        buffers.push(buffer);
    }
    complete(gl, "multisample buffer is incomplete")?;
    Ok(Target {
        framebuffer,
        buffers,
        size,
    })
}

/// A plain picture that the samples are averaged into.
fn resolved_target(gl: &Gl, size: (i32, i32)) -> Result<Target> {
    let framebuffer = need(gl.create_framebuffer(), "no framebuffer")?;
    let buffer = need(gl.create_renderbuffer(), "no renderbuffer")?;
    gl.bind_framebuffer(Gl::FRAMEBUFFER, Some(&framebuffer));
    gl.bind_renderbuffer(Gl::RENDERBUFFER, Some(&buffer));
    gl.renderbuffer_storage(Gl::RENDERBUFFER, Gl::RGBA8, size.0, size.1);
    gl.framebuffer_renderbuffer(
        Gl::FRAMEBUFFER,
        Gl::COLOR_ATTACHMENT0,
        Gl::RENDERBUFFER,
        Some(&buffer),
    );
    complete(gl, "resolve buffer is incomplete")?;
    Ok(Target {
        framebuffer,
        buffers: vec![buffer],
        size,
    })
}

fn shadow_target(gl: &Gl) -> Result<(WebGlTexture, WebGlFramebuffer)> {
    let map = need(gl.create_texture(), "no texture")?;
    gl.bind_texture(Gl::TEXTURE_2D, Some(&map));
    gl.tex_storage_2d(
        Gl::TEXTURE_2D,
        1,
        Gl::DEPTH_COMPONENT24,
        SHADOW_SIZE,
        SHADOW_SIZE,
    );
    for (name, value) in [
        (Gl::TEXTURE_MIN_FILTER, Gl::LINEAR),
        (Gl::TEXTURE_MAG_FILTER, Gl::LINEAR),
        (Gl::TEXTURE_WRAP_S, Gl::CLAMP_TO_EDGE),
        (Gl::TEXTURE_WRAP_T, Gl::CLAMP_TO_EDGE),
        (Gl::TEXTURE_COMPARE_MODE, Gl::COMPARE_REF_TO_TEXTURE),
        (Gl::TEXTURE_COMPARE_FUNC, Gl::LEQUAL),
    ] {
        gl.tex_parameteri(Gl::TEXTURE_2D, name, value as i32);
    }
    let framebuffer = need(gl.create_framebuffer(), "no framebuffer")?;
    gl.bind_framebuffer(Gl::FRAMEBUFFER, Some(&framebuffer));
    gl.framebuffer_texture_2d(
        Gl::FRAMEBUFFER,
        Gl::DEPTH_ATTACHMENT,
        Gl::TEXTURE_2D,
        Some(&map),
        0,
    );
    complete(gl, "shadow buffer is incomplete")?;
    Ok((map, framebuffer))
}

/// The light stands high, to the left and in front: shadows fall down, to the
/// right and away from the viewer.
fn light() -> Mat4 {
    let from = LIGHT_AIM + Vec3::new(-0.45, 1.0, 0.75) * 45.0;
    Mat4::orthographic_rh_gl(-30.0, 30.0, -30.0, 30.0, 1.0, 130.0)
        * Mat4::look_at_rh(from, LIGHT_AIM, Vec3::Y)
}

impl Renderer {
    /// Another picture size. The texts are drawn again for it.
    pub fn resize(&mut self, size: (u32, u32)) -> Result<()> {
        let size = (size.0 as i32, size.1 as i32);
        for old in [&self.smooth, &self.resolved] {
            old.free(&self.gl);
        }
        for text in self.texts.values() {
            self.gl.delete_texture(Some(&text.texture));
        }
        self.texts.clear();
        self.smooth = smooth_target(&self.gl, size)?;
        self.resolved = resolved_target(&self.gl, size)?;
        Ok(())
    }

    pub fn new(gl: Gl, size: (u32, u32)) -> Result<Self> {
        let boxes = need(gl.create_vertex_array(), "no vertex array")?;
        let instances = need(gl.create_buffer(), "no buffer")?;
        gl.bind_vertex_array(Some(&boxes));
        gl.bind_buffer(Gl::ARRAY_BUFFER, Some(&instances));
        for (place, parts) in [(0, 3), (1, 3), (2, 3), (3, 2)] {
            let (stride, offset) = (FLOATS as i32 * 4, place as i32 * 12);
            gl.enable_vertex_attrib_array(place);
            gl.vertex_attrib_pointer_with_i32(place, parts, Gl::FLOAT, false, stride, offset);
            gl.vertex_attrib_divisor(place, 1);
        }
        let solid_vert = include_str!("shaders/solid.vert");
        let (shadow_map, shadow) = shadow_target(&gl)?;
        let size = (size.0 as i32, size.1 as i32);
        Ok(Self {
            solid: program(&gl, solid_vert, include_str!("shaders/solid.frag"))?,
            depth: program(&gl, solid_vert, include_str!("shaders/depth.frag"))?,
            ground: program(
                &gl,
                include_str!("shaders/ground.vert"),
                include_str!("shaders/ground.frag"),
            )?,
            text: program(
                &gl,
                include_str!("shaders/text.vert"),
                include_str!("shaders/text.frag"),
            )?,
            empty: need(gl.create_vertex_array(), "no vertex array")?,
            smooth: smooth_target(&gl, size)?,
            resolved: resolved_target(&gl, size)?,
            boxes,
            instances,
            shadow_map,
            shadow,
            texts: HashMap::new(),
            gl,
        })
    }

    /// Draws the scene and puts it on the canvas.
    pub fn draw(&mut self, scene: &Scene) -> Result<()> {
        let mut floats = Vec::with_capacity(scene.solids.len() * FLOATS);
        for solid in &scene.solids {
            floats.extend(solid.base.to_array());
            floats.extend(solid.size.to_array());
            floats.extend(solid.color.map(|part| f32::from(part) / 255.0));
            floats.push(f32::from(u8::from(solid.sides)));
            floats.push(solid.slope);
        }
        let bytes: Vec<u8> = floats.iter().flat_map(|f| f.to_le_bytes()).collect();
        let count = scene.solids.len() as i32;
        let gl = self.gl.clone();
        gl.bind_buffer(Gl::ARRAY_BUFFER, Some(&self.instances));
        gl.buffer_data_with_u8_array(Gl::ARRAY_BUFFER, &bytes, Gl::DYNAMIC_DRAW);

        gl.enable(Gl::DEPTH_TEST);
        gl.disable(Gl::BLEND);
        gl.bind_framebuffer(Gl::FRAMEBUFFER, Some(&self.shadow));
        gl.viewport(0, 0, SHADOW_SIZE, SHADOW_SIZE);
        gl.clear(Gl::DEPTH_BUFFER_BIT);
        self.boxes(&self.depth, light(), count);

        let (width, height) = self.smooth.size;
        gl.bind_framebuffer(Gl::FRAMEBUFFER, Some(&self.smooth.framebuffer));
        gl.viewport(0, 0, width, height);
        gl.clear_color(1.0, 1.0, 1.0, 1.0);
        gl.clear(Gl::COLOR_BUFFER_BIT | Gl::DEPTH_BUFFER_BIT);
        gl.bind_texture(Gl::TEXTURE_2D, Some(&self.shadow_map));
        gl.bind_vertex_array(Some(&self.empty));
        self.matrices(&self.ground, scene.view.matrix());
        gl.draw_arrays(Gl::TRIANGLE_STRIP, 0, 4);
        self.boxes(&self.solid, scene.view.matrix(), count);

        gl.disable(Gl::DEPTH_TEST);
        gl.enable(Gl::BLEND);
        gl.blend_func(Gl::ONE, Gl::ONE_MINUS_SRC_ALPHA);
        gl.bind_vertex_array(Some(&self.empty));
        for label in &scene.labels {
            self.label(label)?;
        }
        self.show();
        match gl.get_error() {
            Gl::NO_ERROR => Ok(()),
            code => Err(JsValue::from_str(&format!("WebGL error {code:#x}"))),
        }
    }

    fn matrices(&self, program: &WebGlProgram, camera: Mat4) {
        self.gl.use_program(Some(program));
        for (name, matrix) in [("camera", camera), ("light", light())] {
            let place = self.gl.get_uniform_location(program, name);
            self.gl.uniform_matrix4fv_with_f32_array(
                place.as_ref(),
                false,
                &matrix.to_cols_array(),
            );
        }
    }

    fn boxes(&self, program: &WebGlProgram, camera: Mat4, count: i32) {
        self.matrices(program, camera);
        self.gl.bind_vertex_array(Some(&self.boxes));
        self.gl.draw_arrays_instanced(Gl::TRIANGLES, 0, 36, count);
    }

    /// Averages the samples, then copies the picture to the canvas.
    fn show(&self) {
        let (w, h) = self.smooth.size;
        for (from, to) in [
            (&self.smooth, Some(&self.resolved.framebuffer)),
            (&self.resolved, None),
        ] {
            self.gl
                .bind_framebuffer(Gl::READ_FRAMEBUFFER, Some(&from.framebuffer));
            self.gl.bind_framebuffer(Gl::DRAW_FRAMEBUFFER, to);
            self.gl
                .blit_framebuffer(0, 0, w, h, 0, 0, w, h, Gl::COLOR_BUFFER_BIT, Gl::NEAREST);
        }
    }

    fn label(&mut self, label: &Label) -> Result<()> {
        let key = (
            label.text.clone(),
            label.px.to_bits(),
            label.color,
            label.mono,
        );
        if !self.texts.contains_key(&key) {
            let made = letters(&self.gl, label, self.smooth.size.0 as f32 / WIDTH)?;
            self.texts.insert(key.clone(), made);
        }
        let text = &self.texts[&key];
        let gl = &self.gl;
        let (width, height) = text.size;
        let room = label.px * TEXT_ROOM;
        let left = match label.align {
            crate::layout::Align::Left => label.x - room,
            crate::layout::Align::Middle => label.x - width / 2.0,
            crate::layout::Align::Right => label.x - width + room,
        };
        gl.use_program(Some(&self.text));
        gl.bind_texture(Gl::TEXTURE_2D, Some(&text.texture));
        let place = gl.get_uniform_location(&self.text, "place");
        // Whole pixels keep the letters sharp.
        let top = (label.y - height / 2.0).round();
        gl.uniform4f(place.as_ref(), left.round(), top, width, height);
        let page = gl.get_uniform_location(&self.text, "page");
        gl.uniform2f(page.as_ref(), WIDTH, HEIGHT);
        gl.draw_arrays(Gl::TRIANGLE_STRIP, 0, 4);
        Ok(())
    }
}

/// Draws a text with the 2D canvas and hands it to the graphics card.
fn letters(gl: &Gl, label: &Label, scale: f32) -> Result<Text> {
    let document = need(web_sys::window().and_then(|w| w.document()), "no document")?;
    let canvas: HtmlCanvasElement = document.create_element("canvas")?.dyn_into()?;
    // A canvas that is read often is drawn by the processor. On the graphics card
    // the edge of a letter depends on what was drawn before it.
    let options = js_sys::Object::new();
    let often = JsValue::from_str("willReadFrequently");
    js_sys::Reflect::set(&options, &often, &JsValue::TRUE)?;
    let found = canvas.get_context_with_context_options("2d", &options)?;
    let context: CanvasRenderingContext2d = need(found, "no 2D canvas")?.dyn_into()?;
    let zoom = TEXT_SCALE * scale;
    let px = label.px * zoom;
    let font = format!("700 {px}px {}", if label.mono { "Code" } else { "Inter" });
    context.set_font(&font);
    let room = px * TEXT_ROOM;
    let wide = context.measure_text(&label.text)?.width() as f32 + 2.0 * room;
    // Even sizes, so that two texels fall on each pixel.
    let size = |value: f32| ((value / zoom).ceil() * zoom) as u32;
    canvas.set_width(size(wide));
    canvas.set_height(size(px * 1.5));
    let middle = f64::from(canvas.height()) / 2.0;
    let [r, g, b] = label.color;
    // Setting the size has cleared the font.
    context.set_font(&font);
    context.set_text_baseline("alphabetic");
    context.set_fill_style_str(&format!("#{r:02x}{g:02x}{b:02x}"));
    context.fill_text(&label.text, f64::from(room), middle + f64::from(px) * 0.36)?;

    let texture = need(gl.create_texture(), "no texture")?;
    gl.bind_texture(Gl::TEXTURE_2D, Some(&texture));
    gl.pixel_storei(Gl::UNPACK_PREMULTIPLY_ALPHA_WEBGL, 1);
    gl.tex_image_2d_with_u32_and_u32_and_html_canvas_element(
        Gl::TEXTURE_2D,
        0,
        Gl::RGBA as i32,
        Gl::RGBA,
        Gl::UNSIGNED_BYTE,
        &canvas,
    )?;
    for (name, value) in [
        (Gl::TEXTURE_MIN_FILTER, Gl::LINEAR),
        (Gl::TEXTURE_MAG_FILTER, Gl::LINEAR),
        (Gl::TEXTURE_WRAP_S, Gl::CLAMP_TO_EDGE),
        (Gl::TEXTURE_WRAP_T, Gl::CLAMP_TO_EDGE),
    ] {
        gl.tex_parameteri(Gl::TEXTURE_2D, name, value as i32);
    }
    let pixels = |texels: u32| texels as f32 / zoom;
    Ok(Text {
        texture,
        size: (pixels(canvas.width()), pixels(canvas.height())),
    })
}
